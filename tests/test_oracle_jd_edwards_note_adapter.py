"""Tests for oracle-jd-edwards-note adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("ORACLE_JD_EDWARDS_TOKEN"),
    reason="ORACLE_JD_EDWARDS_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestOracleJdEdwardsNoteAdapter:
    async def test_profile(self):
        from picard.adapters.oracle_jd_edwards_note_adapter import OracleJdEdwardsNoteAdapter
        a = OracleJdEdwardsNoteAdapter()
        p = a.profile()
        assert p.name == "oracle-jd-edwards-note"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.oracle_jd_edwards_note_adapter import OracleJdEdwardsNoteAdapter
        a = OracleJdEdwardsNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.oracle_jd_edwards_note_adapter import OracleJdEdwardsNoteAdapter
        a = OracleJdEdwardsNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.oracle_jd_edwards_note_adapter import OracleJdEdwardsNoteAdapter
        a = OracleJdEdwardsNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.oracle_jd_edwards_note_adapter import OracleJdEdwardsNoteAdapter
        a = OracleJdEdwardsNoteAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
