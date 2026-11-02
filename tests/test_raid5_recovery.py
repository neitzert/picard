"""RAID 5 degraded reads: rebuild a chunk after losing or corrupting a piece.

The previous implementation only appeared to work. Parity was XORed against the
wrapper text instead of its payload, and stripe membership lived in process
memory, so a lost chunk came back as wrong data. These tests exercise the paths
that were never covered: a missing adapter, corrupt data, a restart, too many
failures, and the size limit of small adapters.
"""
from __future__ import annotations

import os

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.memory import MemoryAdapter
from picard.chunker import Chunk
from picard.index import Index
from picard.orchestrator import Orchestrator
from picard.raid import RaidLevel, RaidPool, RaidRef


def _adapters(n, max_bytes=4096):
    return [MemoryAdapter(name=f"mem-{i}", max_chunk_bytes=max_bytes) for i in range(n)]


def _chunk(n_bytes, idx=0):
    return Chunk(1, "m1", 0, idx, 1, os.urandom(n_bytes)).encode()


SIZES = [0, 1, 2, 3, 17, 100, 333, 1000]


@pytest.mark.asyncio
class TestDegradedReads:
    @pytest.mark.parametrize("n", [3, 4, 5])
    @pytest.mark.parametrize("size", SIZES)
    async def test_any_single_adapter_can_be_lost(self, n, size):
        adapters = _adapters(n)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        chunks = [_chunk(size, i) for i in range(n * 2)]  # parity visits every slot
        refs = [await pool.write_chunk(c) for c in chunks]
        for lost in range(n):
            saved = dict(adapters[lost].store)
            adapters[lost].store.clear()
            for ref, chunk in zip(refs, chunks):
                assert await pool.read_chunk(ref) == chunk, f"lost adapter {lost}"
            adapters[lost].store.update(saved)

    async def test_two_lost_adapters_is_an_error_not_wrong_data(self):
        adapters = _adapters(4)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        ref = await pool.write_chunk(_chunk(300))
        adapters[0].store.clear()
        adapters[1].store.clear()
        with pytest.raises(OSError):
            await pool.read_chunk(ref)

    async def test_survives_restart(self):
        adapters = _adapters(3)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        chunks = [_chunk(200, i) for i in range(5)]
        refs = [await pool.write_chunk(c) for c in chunks]
        adapters[1].store.clear()
        fresh = RaidPool(adapters, RaidLevel.RAID5)  # no in-memory state at all
        for ref, chunk in zip(refs, chunks):
            assert await fresh.read_chunk(ref) == chunk

    async def test_corrupt_piece_is_rebuilt_from_parity(self):
        adapters = _adapters(3)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        chunk = _chunk(300)
        ref = await pool.write_chunk(chunk)
        victim = RaidRef.unpack(ref.location).refs[0]
        adapters[0].store[victim.location] = Chunk(
            1, "x", 0, 0, 3, b"garbage-bytes-of-the-wrong-content"
        ).encode()
        assert await pool.read_chunk(ref) == chunk

    async def test_missing_parity_with_all_data_present_reads_fine(self):
        adapters = _adapters(3)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        chunk = _chunk(120)
        ref = await pool.write_chunk(chunk)
        meta = RaidRef.unpack(ref.location)
        pi = meta.r5["pi"]
        adapters[pi].store.pop(meta.refs[pi].location)
        assert await pool.read_chunk(ref) == chunk

    async def test_data_piece_and_parity_both_lost_is_an_error(self):
        adapters = _adapters(3)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        ref = await pool.write_chunk(_chunk(120))
        pi = RaidRef.unpack(ref.location).r5["pi"]
        adapters[pi].store.clear()
        adapters[(pi + 1) % 3].store.clear()
        with pytest.raises(OSError):
            await pool.read_chunk(ref)


@pytest.mark.asyncio
class TestWriteSide:
    async def test_parity_position_rotates(self):
        pool = RaidPool(_adapters(4), RaidLevel.RAID5)
        positions = []
        for i in range(8):
            ref = await pool.write_chunk(_chunk(50, i))
            positions.append(RaidRef.unpack(ref.location).r5["pi"])
        assert set(positions) == {0, 1, 2, 3}

    async def test_failed_write_leaves_no_pieces(self):
        adapters = _adapters(3)

        async def boom(_):
            raise RuntimeError("down")

        adapters[2].write_chunk = boom
        pool = RaidPool(adapters, RaidLevel.RAID5)
        with pytest.raises(RuntimeError):
            await pool.write_chunk(_chunk(100))
        assert sum(len(a.store) for a in adapters) == 0

    async def test_delete_removes_every_piece(self):
        adapters = _adapters(4)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        ref = await pool.write_chunk(_chunk(200))
        assert await pool.delete_chunk(ref) is True
        assert sum(len(a.store) for a in adapters) == 0

    async def test_pieces_fit_small_adapters(self):
        adapters = _adapters(3, max_bytes=300)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        limit = pool.profile().max_chunk_bytes
        assert 0 < limit < 2 * 300
        # An encoded chunk right at the pool's advertised limit.
        chunk = _chunk(int((limit - 64) * 3 / 4))
        assert len(chunk) <= limit
        ref = await pool.write_chunk(chunk)
        assert max(len(v) for a in adapters for v in a.store.values()) <= 300
        assert await pool.read_chunk(ref) == chunk

    async def test_old_stripe_format_refs_read_directly_or_fail_loudly(self):
        adapters = _adapters(3)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        enc = _chunk(80)
        legacy_ref = await adapters[0].write_chunk(enc)
        loc = RaidRef(refs=(legacy_ref,), stripe_id=7).pack()
        ref = StoredChunkRef(pool.profile().name, loc)
        assert await pool.read_chunk(ref) == enc
        adapters[0].store.clear()
        with pytest.raises(OSError):  # an error, never wrong data
            await pool.read_chunk(ref)


@pytest.mark.asyncio
class TestThroughTheOrchestrator:
    @pytest.mark.parametrize("lost", [0, 1, 2])
    async def test_file_survives_losing_one_backend(self, lost):
        adapters = _adapters(3, max_bytes=700)
        pool = RaidPool(adapters, RaidLevel.RAID5)
        orch = Orchestrator([pool], Index(":memory:"), block_size=512)
        data = os.urandom(5000)
        await orch.put("/f.bin", data, "pw")
        adapters[lost].store.clear()
        assert await orch.get("/f.bin", "pw") == data

    async def test_survives_restart_and_loss(self):
        adapters = _adapters(4, max_bytes=900)
        idx = Index(":memory:")
        orch = Orchestrator([RaidPool(adapters, RaidLevel.RAID5)], idx, block_size=400)
        data = os.urandom(3000)
        await orch.put("/f.bin", data, "pw")
        adapters[2].store.clear()
        orch2 = Orchestrator([RaidPool(adapters, RaidLevel.RAID5)], idx, block_size=400)
        assert await orch2.get("/f.bin", "pw") == data

    async def test_two_backends_lost_fails_loudly(self):
        adapters = _adapters(3, max_bytes=700)
        orch = Orchestrator(
            [RaidPool(adapters, RaidLevel.RAID5)], Index(":memory:"), block_size=512
        )
        await orch.put("/f.bin", os.urandom(2000), "pw")
        adapters[0].store.clear()
        adapters[1].store.clear()
        with pytest.raises(Exception):
            await orch.get("/f.bin", "pw")
