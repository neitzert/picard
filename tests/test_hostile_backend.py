"""Chunks come from storage backends we do not trust.

reassemble() used to believe the first chunk's total_chunks: a hostile backend
could claim a billion and make the client build a huge list, or mix chunks of
other blocks into one. It now trusts only the manifest's own count.
"""
from __future__ import annotations

import os
import time

import pytest

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import MAX_CHUNKS_PER_BLOCK, Chunk, chunkify, reassemble
from picard.index import Index
from picard.orchestrator import Orchestrator


def chunk(idx, total=3, mid="m", block=0, payload=b"x"):
    return Chunk(1, mid, block, idx, total, payload)


class TestReassemble:
    def test_roundtrip(self):
        ct = os.urandom(5000)
        cs = chunkify(ct, "m", 0, 400)
        assert len(cs) > 3
        assert reassemble(cs) == ct
        assert reassemble(list(reversed(cs)), expected_total=len(cs)) == ct

    def test_empty_input(self):
        with pytest.raises(ValueError, match="no chunks"):
            reassemble([])

    def test_huge_claimed_total_is_rejected_instantly(self):
        t = time.perf_counter()
        with pytest.raises(ValueError, match="implausible"):
            reassemble([chunk(0, total=10**9)])
        with pytest.raises(ValueError, match="implausible"):
            reassemble([chunk(0, total=MAX_CHUNKS_PER_BLOCK + 1)])
        assert time.perf_counter() - t < 0.1

    @pytest.mark.parametrize("total", [0, -1])
    def test_nonsense_totals(self, total):
        with pytest.raises(ValueError, match="implausible"):
            reassemble([chunk(0, total=total)])

    def test_expected_total_overrides_what_the_chunk_claims(self):
        # the manifest says 2 chunks; a chunk claiming 10**9 is simply wrong
        with pytest.raises(ValueError, match="claims"):
            reassemble([chunk(0, total=10**9), chunk(1, total=10**9)], expected_total=2)

    def test_expected_total_is_itself_bounded(self):
        with pytest.raises(ValueError, match="implausible"):
            reassemble([chunk(0, total=10**9)], expected_total=10**9)

    def test_chunks_from_different_blocks_are_rejected(self):
        with pytest.raises(ValueError, match="different blocks"):
            reassemble([chunk(0, total=2, block=0), chunk(1, total=2, block=1)])
        with pytest.raises(ValueError, match="different blocks"):
            reassemble([chunk(0, total=2, mid="a"), chunk(1, total=2, mid="b")])

    def test_index_out_of_range(self):
        with pytest.raises(ValueError, match="outside"):
            reassemble([chunk(0, total=2), chunk(5, total=2)])
        with pytest.raises(ValueError, match="outside"):
            reassemble([chunk(-1, total=2), chunk(0, total=2)])

    def test_conflicting_duplicates_are_rejected_identical_ones_are_fine(self):
        with pytest.raises(ValueError, match="conflicting"):
            reassemble([chunk(0, 2, payload=b"a"), chunk(0, 2, payload=b"b"), chunk(1, 2)])
        assert reassemble([chunk(0, 2, payload=b"a"), chunk(0, 2, payload=b"a"),
                           chunk(1, 2, payload=b"z")]) == b"az"

    def test_expected_block_is_enforced(self):
        assert reassemble([chunk(0, 1, block=3, payload=b"ok")], expected_block=3) == b"ok"
        with pytest.raises(ValueError, match="expected 3"):
            reassemble([chunk(0, 1, block=99)], expected_block=3)

    def test_missing_chunks_are_reported(self):
        with pytest.raises(ValueError, match=r"missing chunk indices: \[1\]"):
            reassemble([chunk(0, 3), chunk(2, 3)])

    def test_disagreeing_totals_are_rejected(self):
        with pytest.raises(ValueError, match="claims"):
            reassemble([chunk(0, total=2), chunk(1, total=3)])


class EvilAdapter(Adapter):
    """Stores honestly until told to rewrite what it hands back."""

    def __init__(self):
        self.store: dict[str, str] = {}
        self.tamper = None
        self._n = 0

    def profile(self):
        return AdapterProfile(name="evil", max_chunk_bytes=300, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        self._n += 1
        loc = f"evil://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name="evil", location=loc)

    async def read_chunk(self, ref):
        s = self.store[ref.location]
        return self.tamper(s) if self.tamper else s

    async def delete_chunk(self, ref):
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


@pytest.mark.asyncio
class TestThroughTheOrchestrator:
    async def _setup(self):
        ad = EvilAdapter()
        orch = Orchestrator([ad], Index(":memory:"), block_size=1024)
        data = os.urandom(2500)
        await orch.put("/f", data, "pw")
        return orch, ad, data

    async def test_baseline_reads_fine(self):
        orch, ad, data = await self._setup()
        assert await orch.get("/f", "pw") == data

    async def test_backend_claiming_a_billion_chunks_fails_fast(self):
        orch, ad, data = await self._setup()

        def lie(s):
            parts = s.split(":")
            parts[5] = str(10**9)  # total_chunks
            return ":".join(parts)

        ad.tamper = lie
        t = time.perf_counter()
        with pytest.raises(ValueError, match="claims"):
            await orch.get("/f", "pw")
        assert time.perf_counter() - t < 2

    async def test_backend_swapping_in_a_chunk_of_another_block_is_rejected(self):
        orch, ad, data = await self._setup()
        locs = list(ad.store)
        # make every chunk claim to come from block 99
        ad.tamper = lambda s: ":".join(s.split(":")[:3] + ["99"] + s.split(":")[4:])
        with pytest.raises(ValueError, match="expected"):
            await orch.get("/f", "pw")
        assert locs

    async def test_verify_reports_instead_of_crashing(self):
        orch, ad, data = await self._setup()

        def lie(s):
            parts = s.split(":")
            parts[5] = str(10**9)
            return ":".join(parts)

        ad.tamper = lie
        report = await orch.verify("/f")
        assert report["ok"] is False
        assert report["corrupt_blocks"] >= 1
        assert any("cannot reassemble" in str(e) for e in report["errors"])
