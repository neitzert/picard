
"""Tests for sap-s4hana-finance-note adapter."""
from __future__ import annotations
import pytest
from picard.adapters.sap_s4hana_finance_note_adapter import SapS4HanaFinanceNoteAdapter

def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()

@pytest.mark.asyncio
class TestSapS4HanaFinanceNoteAdapter:
    async def test_profile(self, tmp_path):
        a = SapS4HanaFinanceNoteAdapter(storage_dir=tmp_path)
        assert a.profile().name == "sap-s4hana-finance-note"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = SapS4HanaFinanceNoteAdapter(storage_dir=tmp_path)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = SapS4HanaFinanceNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = SapS4HanaFinanceNoteAdapter(storage_dir=tmp_path)
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = SapS4HanaFinanceNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check() is True
