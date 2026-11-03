"""RAID controller — redundancy across adapter pools.

Wraps a set of adapters and provides RAID-like data distribution:
  - RAID 0: striping (round-robin across adapters)
  - RAID 1: mirroring (write to all adapters)
  - RAID 5: striping with single parity
  - RAID 10: striped mirrors (mirror groups, striped across groups)

The RaidPool itself implements the Adapter interface, so it can be
used as a drop-in replacement anywhere an Adapter is expected.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk
from picard.envelope import wire_tag


class RaidLevel(str, Enum):
    RAID0 = "raid0"
    RAID1 = "raid1"
    RAID5 = "raid5"
    RAID10 = "raid10"
    ERASURE = "erasure"


# Header and base64 slack added around every RAID 5 piece.
_R5_WRAP_OVERHEAD = 80


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    """XOR two byte strings, padding the shorter one with zeros."""
    length = max(len(a), len(b))
    ai = int.from_bytes(a.ljust(length, b"\x00"), "big")
    bi = int.from_bytes(b.ljust(length, b"\x00"), "big")
    return (ai ^ bi).to_bytes(length, "big")


@dataclass(frozen=True, slots=True)
class RaidRef:
    """Reference that tracks chunk placement across multiple adapters."""

    refs: tuple[StoredChunkRef, ...]
    parity_refs: tuple[StoredChunkRef, ...] = ()
    stripe_id: int = -1
    shard_indices: tuple[int, ...] = ()
    # RAID 5 self-describing metadata: {"len", "pl", "pi", "dg"}; None for
    # other levels and for chunks written by the old stripe-registry code.
    r5: dict | None = None

    def pack(self) -> str:
        data: dict = {
            "refs": [
                {"adapter_name": r.adapter_name, "location": r.location}
                for r in self.refs
            ],
        }
        if self.parity_refs:
            data["parity_refs"] = [
                {"adapter_name": r.adapter_name, "location": r.location}
                for r in self.parity_refs
            ]
        if self.stripe_id >= 0:
            data["stripe_id"] = self.stripe_id
        if self.shard_indices:
            data["shard_indices"] = list(self.shard_indices)
        if self.r5 is not None:
            data["r5"] = self.r5
        return json.dumps(data, separators=(",", ":"))

    @classmethod
    def unpack(cls, location: str) -> RaidRef:
        data = json.loads(location)
        refs = tuple(
            StoredChunkRef(adapter_name=r["adapter_name"], location=r["location"])
            for r in data["refs"]
        )
        parity_refs = tuple(
            StoredChunkRef(adapter_name=r["adapter_name"], location=r["location"])
            for r in data.get("parity_refs", [])
        )
        stripe_id = data.get("stripe_id", -1)
        shard_indices = tuple(data.get("shard_indices", []))
        return cls(
            refs=refs,
            parity_refs=parity_refs,
            stripe_id=stripe_id,
            shard_indices=shard_indices,
            r5=data.get("r5"),
        )


class RaidPool(Adapter):
    """Adapter wrapper that distributes chunks across a pool with redundancy."""

    def __init__(
        self,
        adapters: list[Adapter],
        level: RaidLevel = RaidLevel.RAID0,
        *,
        mirror_count: int = 2,
        erasure_k: int = 4,
        erasure_m: int = 6,
    ) -> None:
        if len(adapters) < 2:
            raise ValueError("RaidPool requires at least 2 adapters")
        if level == RaidLevel.RAID5 and len(adapters) < 3:
            raise ValueError("RAID 5 requires at least 3 adapters")
        if level == RaidLevel.RAID10:
            if len(adapters) < 4:
                raise ValueError("RAID 10 requires at least 4 adapters")
            if len(adapters) % 2 != 0:
                raise ValueError("RAID 10 requires an even number of adapters")
        if level == RaidLevel.ERASURE:
            if not (1 <= erasure_k < erasure_m):
                raise ValueError(
                    f"erasure requires 1 <= erasure_k < erasure_m, "
                    f"got erasure_k={erasure_k} erasure_m={erasure_m}"
                )
            if len(adapters) < erasure_m:
                raise ValueError(
                    f"erasure RS({erasure_k},{erasure_m}) needs at least "
                    f"{erasure_m} adapters, got {len(adapters)}"
                )
        self._erasure_k = erasure_k
        self._erasure_m = erasure_m

        self._adapters = list(adapters)
        # Members are told apart by the name in the refs they return. Adapters of one type (three
        # filesystem directories, two accounts of one service) all report the same name, which
        # sent a read or delete for one member to another. Such members get "<name>#<position>".
        # Refs stored before this keep the bare name and resolve as they always did (last wins).
        names = [a.profile().name for a in self._adapters]
        self._raw_names = names
        self._ids = [n if names.count(n) == 1 else f"{n}#{i}" for i, n in enumerate(names)]
        self._adapter_map: dict[str, Adapter] = dict(zip(self._ids, self._adapters))
        self._legacy_map: dict[str, Adapter] = dict(zip(names, self._adapters))
        self._level = level
        self._mirror_count = min(mirror_count, len(adapters))
        self._counter = 0

    def profile(self) -> AdapterProfile:
        min_bytes = min(a.profile().max_chunk_bytes for a in self._adapters)
        all_persistent = all(a.profile().persistent for a in self._adapters)
        if self._level == RaidLevel.RAID5:
            # Each chunk is cut into n-1 pieces and every piece is base64
            # wrapped with a header, so the caller's chunk may be larger than
            # one piece but not larger than n-1 pieces' worth of payload.
            piece_payload = max(1, (min_bytes - _R5_WRAP_OVERHEAD) * 3 // 4)
            min_bytes = piece_payload * (len(self._adapters) - 1)
        return AdapterProfile(
            name=f"raid-pool-{self._level.value}",
            max_chunk_bytes=min_bytes,
            persistent=all_persistent,
            ordered=False,
        )

    def _label(self, i: int, ref: StoredChunkRef) -> StoredChunkRef:
        """A member's ref, named so the pool can tell which member holds it."""
        if self._ids[i] == ref.adapter_name:
            return ref
        return StoredChunkRef(adapter_name=self._ids[i], location=ref.location)

    def _raw(self, ref: StoredChunkRef) -> StoredChunkRef:
        """The ref as the member itself knows it, for handing back to the member."""
        try:
            i = self._ids.index(ref.adapter_name)
        except ValueError:
            return ref
        return StoredChunkRef(adapter_name=self._raw_names[i], location=ref.location)

    async def _wr(self, i: int, encoded: str) -> StoredChunkRef:
        return self._label(i, await self._adapters[i].write_chunk(encoded))

    @staticmethod
    def _single_ref(pool_name: str, ref: StoredChunkRef) -> StoredChunkRef:
        """A pool-level ref that stands for one member's piece, so the pool can delete it."""
        return StoredChunkRef(adapter_name=pool_name, location=RaidRef(refs=(ref,)).pack())

    async def list_sealed(self, tags: Sequence[str]) -> Sequence[StoredChunkRef]:
        """Pieces of sealed chunks, one pool-level ref per member piece.

        A put killed half way leaves pieces on some members and no ref anywhere. Mirrors keep
        the envelope whole; RAID 5 and erasure pieces carry the tag in their wrapper.
        """
        results = await asyncio.gather(
            *(a.list_sealed(tags) for a in self._adapters), return_exceptions=True,
        )
        name = self.profile().name
        seen: set[tuple[str, str]] = set()
        out: list[StoredChunkRef] = []
        for i, res in enumerate(results):
            if isinstance(res, BaseException):
                continue
            for r in res:
                r = self._label(i, r)
                if (r.adapter_name, r.location) not in seen:
                    seen.add((r.adapter_name, r.location))
                    out.append(self._single_ref(name, r))
        return out

    async def iter_chunks(self) -> Sequence[tuple[StoredChunkRef, float | None]]:
        """Every piece on every member, as pool-level refs (see list_sealed)."""
        results = await asyncio.gather(
            *(a.iter_chunks() for a in self._adapters), return_exceptions=True,
        )
        name = self.profile().name
        out: list[tuple[StoredChunkRef, float | None]] = []
        for i, res in enumerate(results):
            if isinstance(res, BaseException):
                raise res  # a member that cannot be listed makes the whole listing untrustworthy
            out.extend((self._single_ref(name, self._label(i, r)), mtime) for r, mtime in res)
        return out

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if self._level == RaidLevel.RAID0:
            return await self._write_raid0(encoded_chunk)
        elif self._level == RaidLevel.RAID1:
            return await self._write_raid1(encoded_chunk)
        elif self._level == RaidLevel.RAID5:
            return await self._write_raid5(encoded_chunk)
        elif self._level == RaidLevel.RAID10:
            return await self._write_raid10(encoded_chunk)
        elif self._level == RaidLevel.ERASURE:
            return await self._write_erasure(encoded_chunk)
        raise ValueError(f"unsupported RAID level: {self._level}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        raid_ref = RaidRef.unpack(ref.location)

        if self._level == RaidLevel.ERASURE:
            return await self._read_erasure(raid_ref)

        if self._level == RaidLevel.RAID0:
            return await self._read_single(raid_ref.refs[0])

        if self._level in (RaidLevel.RAID1, RaidLevel.RAID10):
            return await self._read_with_fallback(raid_ref.refs)

        if self._level == RaidLevel.RAID5:
            return await self._read_raid5(raid_ref)

        raise ValueError(f"unsupported RAID level: {self._level}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        raid_ref = RaidRef.unpack(ref.location)
        all_refs = list(raid_ref.refs) + list(raid_ref.parity_refs)
        results = await asyncio.gather(
            *(self._delete_from(r) for r in all_refs),
            return_exceptions=True,
        )
        return any(r is True for r in results)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        all_results = await asyncio.gather(
            *(a.list_chunks(manifest_id) for a in self._adapters),
            return_exceptions=True,
        )
        seen_locations: set[tuple[str, str]] = set()
        refs: list[StoredChunkRef] = []
        name = self.profile().name
        for i, result in enumerate(all_results):
            if isinstance(result, Exception):
                continue
            for r in result:
                r = self._label(i, r)
                if (r.adapter_name, r.location) not in seen_locations:
                    seen_locations.add((r.adapter_name, r.location))
                    # pool-level, so the pool (and recover) can delete it
                    refs.append(self._single_ref(name, r))
        return refs

    async def health_check(self) -> bool:
        results = await asyncio.gather(
            *(a.health_check() for a in self._adapters),
            return_exceptions=True,
        )
        healthy = [r for r in results if r is True]

        if self._level == RaidLevel.RAID0:
            return len(healthy) == len(self._adapters)
        elif self._level == RaidLevel.RAID1:
            return len(healthy) >= 1
        elif self._level == RaidLevel.RAID5:
            return len(healthy) >= len(self._adapters) - 1
        elif self._level == RaidLevel.ERASURE:
            return len(healthy) >= self._erasure_k
        elif self._level == RaidLevel.RAID10:
            groups = self._mirror_groups()
            for group in groups:
                group_healthy = sum(
                    1 for i, a in enumerate(self._adapters)
                    if i in group and i < len(results) and results[i] is True
                )
                if group_healthy == 0:
                    return False
            return True
        return False

    # --- Erasure coding (Reed-Solomon via zfec) -----------------------------

    async def _write_erasure(self, encoded_chunk: str) -> StoredChunkRef:
        from picard.erasure import encode as rs_encode

        data = encoded_chunk.encode("utf-8")
        shards = rs_encode(data, self._erasure_k, self._erasure_m)

        # Store each shard as a base64 string -- adapters accept arbitrary strings. Shards of a
        # sealed chunk are prefixed with its correlation tag (base64 has no ':', so the prefix
        # cannot be mistaken for data) so list_sealed() can find them after a crash.
        tag = wire_tag(encoded_chunk)
        prefix = f"T{tag}:" if tag else ""
        shard_strs = [prefix + base64.b64encode(s).decode() for s in shards]

        results = await asyncio.gather(
            *(self._wr(i, shard_strs[i]) for i in range(self._erasure_m))
        )
        raid_ref = RaidRef(
            refs=tuple(results),
            shard_indices=tuple(range(self._erasure_m)),
        )
        return StoredChunkRef(
            adapter_name=self.profile().name,
            location=raid_ref.pack(),
        )

    async def _read_erasure(self, raid_ref: RaidRef) -> str:
        from picard.erasure import decode as rs_decode

        async def _try_read(ref: StoredChunkRef, idx: int) -> tuple[int, bytes | None]:
            try:
                chunk_str = await self._read_single(ref)
                if chunk_str[:1] == "T" and chunk_str[17:18] == ":":
                    chunk_str = chunk_str[18:]
                return idx, base64.b64decode(chunk_str)
            except Exception:
                return idx, None

        results = await asyncio.gather(
            *(_try_read(ref, idx) for ref, idx in zip(raid_ref.refs, raid_ref.shard_indices))
        )

        shards: list[bytes | None] = [None] * self._erasure_m
        for idx, payload in results:
            shards[idx] = payload

        data = rs_decode(shards, self._erasure_k, self._erasure_m)
        return data.decode("utf-8")

    # --- RAID 5 (compat) ----------------------------------------------------

    async def flush_parity(self) -> None:
        """No-op. RAID 5 parity is written with every chunk, nothing is pending."""

    # --- RAID 0 (striping) --------------------------------------------------

    async def _write_raid0(self, encoded_chunk: str) -> StoredChunkRef:
        idx = self._counter % len(self._adapters)
        self._counter += 1
        ref = await self._wr(idx, encoded_chunk)
        raid_ref = RaidRef(refs=(ref,))
        return StoredChunkRef(
            adapter_name=self.profile().name,
            location=raid_ref.pack(),
        )

    # --- RAID 1 (mirroring) -------------------------------------------------

    async def _write_raid1(self, encoded_chunk: str) -> StoredChunkRef:
        results = await asyncio.gather(
            *(self._wr(i, encoded_chunk) for i in range(self._mirror_count))
        )
        raid_ref = RaidRef(refs=tuple(results))
        return StoredChunkRef(
            adapter_name=self.profile().name,
            location=raid_ref.pack(),
        )

    # --- RAID 5 (striping + distributed parity) -----------------------------
    #
    # Every chunk is cut into n-1 equal data pieces plus one XOR parity piece,
    # one piece per adapter, with the parity position rotating per chunk. The
    # returned RaidRef lists all n pieces and their digests, so a chunk can be
    # rebuilt after losing (or corrupting) any single piece, with no state
    # kept in this process.

    async def _write_raid5(self, encoded_chunk: str) -> StoredChunkRef:
        n = len(self._adapters)
        d = n - 1
        raw = encoded_chunk.encode("utf-8")
        piece_len = max(1, -(-len(raw) // d))
        padded = raw.ljust(piece_len * d, b"\x00")
        data_pieces = [padded[i * piece_len:(i + 1) * piece_len] for i in range(d)]
        parity = data_pieces[0]
        for piece in data_pieces[1:]:
            parity = _xor_bytes(parity, piece)

        parity_pos = self._counter % n
        self._counter += 1
        data_iter = iter(data_pieces)
        pieces = [
            parity if pos == parity_pos else next(data_iter) for pos in range(n)
        ]
        tag = wire_tag(encoded_chunk)
        group = f"__t{tag}_{uuid.uuid4().hex}" if tag else f"__r5_{uuid.uuid4().hex}"
        wrapped = [
            Chunk(
                version=1, manifest_id=group, block_index=0,
                chunk_index=pos, total_chunks=n, payload=pieces[pos],
            ).encode()
            for pos in range(n)
        ]
        results = await asyncio.gather(
            *(self._wr(pos, wrapped[pos]) for pos in range(n)),
            return_exceptions=True,
        )
        failed = [r for r in results if isinstance(r, BaseException)]
        if failed:
            # A chunk missing a piece at write time is not protected; fail the
            # write and remove the pieces that did land.
            await asyncio.gather(
                *(self._delete_from(r) for r in results
                  if isinstance(r, StoredChunkRef)),
                return_exceptions=True,
            )
            raise failed[0]

        raid_ref = RaidRef(
            refs=tuple(results),
            r5={
                "len": len(raw),
                "pl": piece_len,
                "pi": parity_pos,
                "dg": [hashlib.sha256(p).hexdigest()[:16] for p in pieces],
            },
        )
        return StoredChunkRef(
            adapter_name=self.profile().name,
            location=raid_ref.pack(),
        )

    async def _read_raid5(self, raid_ref: RaidRef) -> str:
        meta = raid_ref.r5
        if meta is None:
            return await self._read_raid5_legacy(raid_ref)

        n = len(raid_ref.refs)
        pi = meta["pi"]
        pl = meta["pl"]

        async def _piece(pos: int) -> bytes:
            wrapped = await self._read_single(raid_ref.refs[pos])
            payload = Chunk.decode(wrapped).payload
            if (
                len(payload) != pl
                or hashlib.sha256(payload).hexdigest()[:16] != meta["dg"][pos]
            ):
                raise ValueError(f"RAID 5 piece {pos} is corrupt")
            return payload

        data_positions = [p for p in range(n) if p != pi]
        results = await asyncio.gather(
            *(_piece(p) for p in data_positions), return_exceptions=True,
        )
        have: dict[int, bytes] = {
            p: r for p, r in zip(data_positions, results) if isinstance(r, bytes)
        }
        missing = [p for p in data_positions if p not in have]
        if missing:
            if len(missing) > 1:
                raise OSError(
                    f"RAID 5: {len(missing)} data pieces unavailable, "
                    f"can only rebuild one"
                )
            try:
                rebuilt = await _piece(pi)
            except Exception as exc:
                raise OSError(
                    "RAID 5: a data piece and the parity piece are both unavailable"
                ) from exc
            for piece in have.values():
                rebuilt = _xor_bytes(rebuilt, piece)
            have[missing[0]] = rebuilt
        data = b"".join(have[p] for p in data_positions)
        return data[: meta["len"]].decode("utf-8")

    async def _read_raid5_legacy(self, raid_ref: RaidRef) -> str:
        """Chunks written before pieces were self-describing.

        Their parity could only be used with in-process state that is gone
        after a restart, and the old rebuild returned wrong data, so only a
        direct read is offered.
        """
        try:
            return await self._read_single(raid_ref.refs[0])
        except Exception as exc:
            raise OSError(
                "RAID 5 chunk written by the old stripe format cannot be rebuilt"
            ) from exc

    # --- RAID 10 (striped mirrors) ------------------------------------------

    async def _write_raid10(self, encoded_chunk: str) -> StoredChunkRef:
        groups = self._mirror_groups()
        group_idx = self._counter % len(groups)
        self._counter += 1

        group = groups[group_idx]
        results = await asyncio.gather(
            *(self._wr(i, encoded_chunk) for i in group)
        )
        raid_ref = RaidRef(refs=tuple(results))
        return StoredChunkRef(
            adapter_name=self.profile().name,
            location=raid_ref.pack(),
        )

    def _mirror_groups(self) -> list[list[int]]:
        group_size = self._mirror_count
        groups = []
        for i in range(0, len(self._adapters), group_size):
            groups.append(list(range(i, min(i + group_size, len(self._adapters)))))
        return groups

    async def capacity(self) -> dict[str, int | None]:
        results = await asyncio.gather(
            *(a.capacity() for a in self._adapters),
            return_exceptions=True,
        )
        total_used = 0
        total_free: int | None = 0
        total_total: int | None = 0
        total_chunks = 0
        for r in results:
            if isinstance(r, Exception):
                continue
            total_used += r.get("used_bytes", 0) or 0
            total_chunks += r.get("chunk_count", 0) or 0
            if total_free is not None and r.get("free_bytes") is not None:
                total_free += r["free_bytes"]
            else:
                total_free = None
            if total_total is not None and r.get("total_bytes") is not None:
                total_total += r["total_bytes"]
            else:
                total_total = None
        return {
            "used_bytes": total_used,
            "free_bytes": total_free,
            "total_bytes": total_total,
            "chunk_count": total_chunks,
        }

    # --- shared read helpers ------------------------------------------------

    async def _read_single(self, ref: StoredChunkRef) -> str:
        adapter = self._adapter_by_name(ref.adapter_name)
        return await adapter.read_chunk(self._raw(ref))

    async def _read_with_fallback(self, refs: tuple[StoredChunkRef, ...]) -> str:
        for ref in refs:
            try:
                adapter = self._adapter_by_name(ref.adapter_name)
                return await adapter.read_chunk(self._raw(ref))
            except Exception:
                continue
        raise OSError(
            f"all {len(refs)} mirrors failed to read chunk"
        )

    async def _delete_from(self, ref: StoredChunkRef) -> bool:
        try:
            adapter = self._adapter_by_name(ref.adapter_name)
            return await adapter.delete_chunk(self._raw(ref))
        except Exception:
            return False

    def _adapter_by_name(self, name: str) -> Adapter:
        adapter = self._adapter_map.get(name) or self._legacy_map.get(name)
        if adapter is None:
            raise LookupError(f"no adapter named {name!r} in pool")
        return adapter
