# picard-store — Scattered Encrypted Storage

PICARD stores data by encrypting it, splitting it into blocks, and scattering chunks across protocol adapters (DNS TXT records, social media posts, MQTT topics, S3 buckets, filesystem directories, Redis keys, and ~470 others across 16 categories). No single adapter holds enough to reconstruct anything.

## Expectations

**Your data might survive. It might not.** This is not S3. Adapters are protocol gaps — social media posts get moderated, DNS records expire, MQTT topics get cleaned, free-tier quotas run out. PICARD is a proof of concept for protocol-level storage, not a backup service.

- **Writes:** Usually work. The filesystem adapter is reliable. Network adapters depend on credentials and rate limits.
- **Reads:** Work if the chunks are still where you left them. `verify` tells you before you need them.
- **Durability:** Use `--profile resilient` (RAID 5) or `--profile paranoid` (RAID 10) if you care. Or don't — the filesystem adapter alone is fine for local work.
- **Speed:** Argon2id key derivation takes ~100ms per block. A 1MB file is ~16 blocks. Do the math. The block cache helps on repeated reads.
- **Concurrency:** SQLite-backed index. One writer at a time. Multiple readers are fine.

## MCP Tools

Connect the MCP server: `picard-mcp` (installed with `pip install -e ".[mcp]"`)

### picard_put

Store content at a virtual path. Returns manifest metadata.

```
path: string       — virtual path (e.g., "/agent/notes/2026-10-07.md")
content: string    — text content to store
encoding: string   — "utf-8" (default) or "base64" (for binary)
```

### picard_get

Retrieve content from a virtual path. Returns the stored content.

```
path: string       — virtual path to retrieve
encoding: string   — "utf-8" (default) or "base64" (for binary)
```

### picard_ls

List contents of a directory. Returns array of entries with path, type, size.

```
path: string       — directory path (default: "/")
```

### picard_rm

Delete a file and its chunks from all adapters.

```
path: string       — virtual path to delete
```

### picard_mkdir

Create a virtual directory.

```
path: string       — directory path to create
parents: boolean   — create intermediate directories (default: true)
```

### picard_stat

Get metadata about a stored path. Returns size, type, version, timestamps, mode.

```
path: string       — virtual path
```

### picard_tree

Get a directory tree as nested structure.

```
path: string       — root path (default: "/")
```

### picard_verify

Check if a file's chunks are still intact on their adapters.

```
path: string       — virtual path to verify
```

## Environment

- `PICARD_PASSPHRASE` — encryption passphrase (required). Set this before the agent starts.
- `PICARD_STORE` — chunk storage directory (default: `~/.picard/chunks`)
- `PICARD_DB` — index database path (default: `~/.picard/index.db`)
- `PICARD_PROFILE` — scatter profile: `stealth`, `resilient`, `speed`, `paranoid` (default: none / round-robin)
- `PICARD_INDEX_PASSPHRASE` — passphrase for encrypted index database (optional)

## Usage Patterns

### Agent scratch storage
```
picard_mkdir("/agent/scratch")
picard_put("/agent/scratch/analysis.json", json_content)
result = picard_get("/agent/scratch/analysis.json")
```

### Namespace by session
```
picard_mkdir("/sessions/abc123")
picard_put("/sessions/abc123/context.md", session_notes)
```

### Check before reading
```
stat = picard_stat("/data/important.csv")
if stat exists:
    content = picard_get("/data/important.csv")
```

### Verify durability
```
result = picard_verify("/data/important.csv")
# result.ok tells you if all chunks are intact
```

## What NOT to store

- Secrets, credentials, API keys — PICARD encrypts at rest, but the passphrase is in an env var and the index tracks paths in cleartext (unless you also set `PICARD_INDEX_PASSPHRASE`).
- Anything larger than ~100MB per file — it works, but Argon2id per block adds up. Use streaming CLI for big files.
- Anything you can't afford to lose — see "Expectations" above.
