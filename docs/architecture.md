# Architecture

## Data Flow

```
                           PICARD Data Pipeline
                           ====================

File (plaintext bytes)
  |
  v
[SHA-256 hash] -- stored in manifest for integrity verification
  |
  v
[Split into blocks] -- default 64 KiB per block
  |
  v
[Per-block encryption] -- AES-256-GCM, one key per file (v3) or per block (v2), fresh nonce per block
  |
  v
[Block digest] -- SHA-256 of ciphertext, stored in manifest
  |
  v
[Chunkify] -- split ciphertext block into adapter-sized PCHK chunks
  |
  v
[Envelope seal] -- (optional) wrap with per-adapter sub-key, removes PCHK header
  |
  v
[Scatter] -- round-robin across adapters (or RAID pool)
  |
  v
[Index] -- SQLite records: manifest -> blocks -> chunks -> adapter locations
```

Retrieval reverses the pipeline: gather chunks from adapters, unseal envelopes,
reassemble blocks, verify digests, decrypt, verify plaintext hash.

## Encryption

PICARD uses AES-256-GCM for authenticated encryption with Argon2id for key derivation.

### Key Derivation

```
passphrase --> Argon2id --> 32-byte master key
                 |
                 +-- time_cost:   3
                 +-- memory_cost: 65536 (64 MiB)
                 +-- parallelism: 4
                 +-- salt:        16 random bytes (per file in v3, per block in v2)
```

Every block gets a fresh random nonce, so identical plaintext blocks produce
different ciphertext. Two formats exist for the key:

- **v3 (default): one Argon2id run per file.** A random salt is generated when a file
  is written and the derived key encrypts every block of that file. Writing or reading a
  file costs one derivation (about 30 ms) instead of one per block. Each block's index is
  authenticated as GCM associated data, so blocks cannot be reordered or moved to another
  position. The manifest id is deliberately not part of the associated data, because `cp`
  and `rollback` share ciphertext between manifests.
- **v2: one Argon2id run per block.** Every block carries its own salt, so each block is
  independently decryptable but costs about 85 ms of CPU and 64 MiB of memory to open.

Both are always readable. The setting `block_kdf` in `[general]` (or the **Key derivation
for new files** control in the dashboard, or `PICARD_BLOCK_KDF`) chooses what *new* writes
use: `per-file` (default) or `per-block`. Changing it never rewrites existing data, and
files written either way stay readable together, including different versions of one path.

Key derivation runs off the event loop and at most two derivations run at once (each uses
64 MiB), so a large upload cannot stall the dashboard or exhaust memory.

### Ciphertext Format (v2 and v3)

```
[version 1B][alg 1B][salt 16B][nonce 12B][AES-256-GCM ciphertext + 16B GCM tag]
```

Version is `0x03` (per-file key, salt shared by all blocks of the file) or `0x02`
(per-block key). Algorithm `0x01` denotes AES-256-GCM with Argon2id key derivation.
The version and algorithm bytes enable future cipher rotation without re-encrypting
every stored chunk across all adapters.

`decrypt()` accepts v3, v2 and the legacy format (no version/alg prefix) for backward
compatibility with data written before the header was introduced.

### Derived Key Cache

Since Argon2id is intentionally expensive (~100ms per call at these parameters),
a `DerivedKeyCache` stores recently derived keys keyed by `(HMAC-SHA256(passphrase), salt)`,
where the HMAC uses a per-boot random 32-byte secret so cache keys cannot be brute-forced
from a core dump.
Max 16 entries, 5-minute TTL. The raw passphrase is never stored.

## Opening a store

The dashboard, the MCP server and WebDAV run unattended, so none of them can prompt. All of them (and the CLI) look for
the data passphrase in the same order: the `PICARD_PASSPHRASE` environment variable, the system keyring entry for this
store, the keyring's `default` entry, and only the CLI then prompts. `picard keyring set` stores it once (Windows
Credential Manager, macOS Keychain or the Secret Service); entries are keyed by the index file, so two stores can have
different passphrases. `picard keyring status` shows where a store's passphrase would come from, never the passphrase.

A store becomes *sealed* the first time the CLI writes to it (the CLI always has a passphrase). From then on every entry
point must open it with the passphrase, because it needs the key ring to read and write consistently; one that cannot
refuses to start with a message saying so instead of silently reading garbage. A store that was never sealed stays
unsealed. Sealing is a property of each chunk: sealed and plain chunks can sit side by side and both read correctly.

`picard.runtime.build_runtime` is the one place that builds the index, adapters (RAID pools and erasure parameters
included), key ring and orchestrator for the dashboard, MCP and WebDAV, so they cannot drift apart again. The index
comes from `PICARD_DB`, else the config's `index_db`; adapters from `config.toml`.

## Concurrent writers

Several things can write at once: concurrent requests to the dashboard or MCP server, and separate processes (the CLI
next to the dashboard) sharing one plain index file. The index is a SQLite database in WAL mode, and the operations
that used to read-then-write are now single transactions that take SQLite's write lock first (`BEGIN IMMEDIATE`):

- **Version numbers** are assigned inside the transaction that saves the manifest. Before, two puts to one path both
  read "next version = N" and saved the same version (20 concurrent puts all got version 1).
- **Deleting** removes the manifests and, in the same transaction, works out which chunks nothing else references and
  queues them in `pending_deletes`. Only then are backends contacted, and each queue entry is claimed again just before
  its delete (a chunk that something references after all is left alone). `cp` and `rollback` check inside their own
  transaction that the source manifest still exists, so a copy can never point at chunks a delete has already decided
  to remove. Before, a copy racing a delete left an unreadable file every time. A backend that refuses a delete no
  longer blocks the delete or loses track of the chunk: it stays queued and `picard recover` retries it. `du` reports
  the queue and `rm`/`purge` warn about it.
- **`mv`** moves every version in one transaction, so a crash cannot split the history between two paths. A
  directory moves with everything below it, deleted files included (they stay restorable at the new path), also when
  the directory exists only because files live under it. The rules follow `rename(2)`: not into itself, not onto a file
  or a non-empty directory, a file cannot replace a directory; anything else at the destination is replaced and keeps
  its history.
- **`reseal`** writes the new chunk, switches the index, then deletes the old chunk. A reader that loaded its manifest
  just before the switch re-asks the index for the chunk's new location when its read fails. A chunk deleted by someone
  else mid-scan is counted as vanished, not as a failure.
- **`recover`** only touches operations whose owner is gone. Each journal entry records the process that started it;
  recover skips entries this process is still running and entries of another process that is alive (`--force` overrides
  the second case). Process liveness is checked without `os.kill(pid, 0)`, which on Windows terminates the process.
- **An encrypted index** is a private in-memory copy written back whole, so two processes would silently overwrite each
  other. The first process takes a lock on `<index>.lock`; a second one is refused with a message saying which process
  has it. Use a plain index if the dashboard and the CLI must run at the same time.

## Deleting and History

Every `put` to an existing path adds a version; nothing is overwritten. What `rm` does is a setting,
`rm_mode` in `[general]` (also `PICARD_RM_MODE`, the dashboard, `--keep-history` / `--purge`):

- **`purge`** (default): every version of the path is deleted and so are its chunks, except chunks
  another manifest still references (`cp` and `rollback` share them). Nothing can be restored.
- **`tombstone`**: a deletion marker (a manifest with `file_type = "tombstone"` and no blocks) becomes
  the newest version. The path disappears from listings, `tree`, `find`, `du` file counts and reads,
  but older versions and their chunks stay: `get_version` still reads them, `picard undelete` removes
  the marker so the previous version is current again, and `rollback` can restore any version. A new
  `put` after a delete simply becomes the next version.

Tombstoned history costs storage. `du` reports it as `history` (versions, chunks, bytes). `picard purge`
removes a path completely, markers included, and `picard prune --keep N` drops all but the newest N
versions. Both only delete a chunk when no other manifest uses it, and a backend that refuses a delete
leaves the index untouched so a retry finishes the job. Directories and symlinks hold no data and are
always purged.

## Key Hierarchy

For multi-adapter deployments, PICARD supports a key hierarchy:

```
passphrase (or keyfile)
  |
  v
Argon2id --> master key (32 bytes)
               |
               v
           HKDF-SHA256 --> sub-key per adapter (keyed by adapter name + version)
               |
               v
           AES-256-GCM --> sealed envelope per chunk
```

The `KeyRing` manages sub-key derivation and rotation.

**Rotation.** `picard rotate-key ADAPTER` (or `Orchestrator.rotate_key`) moves one adapter to the
next sub-key version. New chunks for that adapter are sealed under the new key; chunks already
stored are left alone and stay readable, because every sealed envelope records the key version
that sealed it:

```
v1: [1 1B][tag 8B][nonce 12B][ciphertext+tag]            sub-key version 1 (37 bytes overhead)
v2: [2 1B][key_version 2B][tag 8B][nonce 12B][ciphertext+tag]   later versions (39 bytes overhead)
```

The current version of each adapter is stored in the index (table `key_versions`), so it survives
restarts and is picked up by other running processes at the start of their next write. Rotation does
not re-encrypt existing chunks by itself. `picard reseal` (or `Orchestrator.reseal`) does that: for each
chunk sealed under an older key it writes the re-sealed chunk first, switches the index to it in one
transaction (every manifest sharing the chunk moves together) and only then deletes the old chunk, so a
crash at any point leaves either the old chunk in use or an unreferenced new one that `recover` removes.
The data blocks are not touched. Without a reseal, data sealed under an old key stays protected by that
key until it is rewritten.

**The master key is the same in every process.** A passphrase needs a salt, and `load_master_key`
generates a random one when none is given; each run then used to derive a different key and could not read
what an earlier run had sealed. The salt is now stored in the index (table `master_key`, with a keyed check
value) the first time a store is used and reused afterwards. A wrong passphrase or key file, or a key file
where a passphrase was used, is reported as such instead of surfacing as an authentication error mid-read.
The salt is not secret; losing it (the index) loses the ability to open sealed chunks, as it already
loses the file names.

## PCHK Wire Format

Each chunk is encoded as a tagged string:

```
PCHK:<version>:<manifest_id>:<block_index>:<chunk_index>:<total_chunks>:<base64url_payload>
```

Fields:
- `version`: protocol version (currently `1`)
- `manifest_id`: hex UUID linking chunk to its manifest
- `block_index`: which block of the file (0-based)
- `chunk_index`: which chunk of the block (0-based)
- `total_chunks`: how many chunks in this block
- `base64url_payload`: the actual ciphertext fragment

## Sealed Envelope Format

When a KeyRing is active, PCHK strings are wrapped in an opaque binary envelope:

```
[version 1B][correlation_tag 8B][nonce 12B][ciphertext + GCM tag]
```

The ciphertext contains the original PCHK string, encrypted with the adapter's
HKDF-derived sub-key. The correlation tag is derived deterministically from
the manifest ID so chunks can be grouped without revealing content.
Total overhead: 37 bytes (1 + 8 + 12 + 16 GCM tag).

The sealed format is indistinguishable from random data to anyone without the sub-key.

## Index

The index is a SQLite database with three core tables:

```sql
manifests   -- one row per file version (path, size, hash, metadata, timestamps)
blocks      -- one row per encrypted block (digest, size)
chunks      -- one row per scattered chunk (adapter, location, status, digest)
```

Plus supporting tables for journal entries and peer registry.

Indexes on `path`, `parent_path`, and `(path, version)` support efficient
directory listing, tree traversal, and version lookup.

The index can be encrypted at rest using the PCIX format: the entire database
is dumped to SQL, encrypted with AES-256-GCM, and written with a `PCIX` magic header.
On open, the encrypted blob is decrypted into an in-memory database.
Activate via `--index-passphrase` on any CLI command or set `PICARD_INDEX_PASSPHRASE`.
Use `picard encrypt-index` / `picard decrypt-index` to convert existing databases.

## RAID Levels

The `RaidPool` wraps multiple adapters and implements the `Adapter` interface:

| Level | Strategy | Min Adapters | Capacity |
|-------|----------|-------------|----------|
| RAID 0 | Stripe chunks round-robin | 2 | Sum of all |
| RAID 1 | Mirror every chunk to N adapters | 2 | Smallest member |
| RAID 5 | Each chunk split into N-1 data pieces plus one rotating XOR parity piece, one per adapter; survives losing or corrupting any one adapter, with no state kept between runs | 3 | (N-1)/N of total |
| RAID 10 | Striped mirrors (mirror groups, striped across groups) | 4 | Half of total |

RAID references are packed as JSON containing each member adapter's ref,
so a single `RaidRef` encodes the locations across all pool members.

## Scatter Profiles

Four built-in profiles control how adapters are selected and grouped:

| Profile | RAID Level | Strategy |
|---------|-----------|----------|
| quiet | RAID 1 | Mirror across multiple adapters for redundancy |
| resilient | RAID 5 | Parity for fault tolerance |
| speed | RAID 0 | Stripe for throughput |
| paranoid | RAID 10 | Striped mirrors for maximum redundancy |

Custom profiles are defined in `config.toml` under `[scatter.<name>]` sections.

## Filesystem Layer

PICARD provides real filesystem semantics on top of the scatter layer:

- **FileType enum**: `regular`, `directory`, `symlink`
- **Manifest metadata**: mode, mtime/ctime/atime, uid/gid, nlink, xattrs
- **Directories**: `mkdir` (with `parents=True`), `rmdir` (empty check), `tree`
- **Symlinks**: `symlink`, `readlink`, `get` follows symlinks (40-hop loop detection)
- **Versioning**: auto-incrementing version per path, `get_version`, `list_versions`, `rollback`
- **Partial reads**: `get_block` (single block), `read_range` (byte offset + length)

### Block Cache

An LRU cache for decrypted plaintext blocks:
- Max 1024 entries, 64 MiB, 5-minute TTL
- Thread-safe (threading.Lock)
- Per-manifest invalidation
- Used by FUSE mount and `read_range`

### Journaling

A write-ahead log (WAL) in the same SQLite database as the index:
- `put()` creates a PENDING entry, updates to IN_PROGRESS after each block
- `save_manifest` and `journal.commit` execute in a single SQLite transaction for atomicity
- On failure: entry is ROLLED_BACK, orphan chunks can be cleaned
- `recover()` scans for incomplete entries and cleans up
- `fsck` checks for incomplete journal entries

### Streaming I/O

For files larger than RAM:
- `put_stream(path, async_iterator, passphrase)` — encrypts and scatters block-by-block as data arrives
- `get_stream(path, passphrase)` — yields decrypted blocks one at a time
