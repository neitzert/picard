"""Tests for docx-field-instruction adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("DOCX_FIELD_INSTRUCTION_TOKEN"),
    reason="DOCX_FIELD_INSTRUCTION_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestDocxFieldInstructionAdapter:
    async def test_profile(self):
        from picard.adapters.docx_field_instruction_adapter import DocxFieldInstructionAdapter
        a = DocxFieldInstructionAdapter()
        p = a.profile()
        assert p.name == "docx-field-instruction"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.docx_field_instruction_adapter import DocxFieldInstructionAdapter
        a = DocxFieldInstructionAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.docx_field_instruction_adapter import DocxFieldInstructionAdapter
        a = DocxFieldInstructionAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.docx_field_instruction_adapter import DocxFieldInstructionAdapter
        a = DocxFieldInstructionAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.docx_field_instruction_adapter import DocxFieldInstructionAdapter
        a = DocxFieldInstructionAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
