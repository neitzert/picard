import asyncio, os
import pytest
from picard.adapters.vertex_tax_note_adapter import VertexTaxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VERTEX_TAX_TOKEN"),
    reason="VERTEX_TAX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VERTEX_TAX_TOKEN"), reason="VERTEX_TAX_TOKEN not set")


def test_vertex_tax_note_round_trip():
    async def _run():
        a = VertexTaxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vertex-tax-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VERTEX_TAX_TOKEN"), reason="VERTEX_TAX_TOKEN not set")


def test_vertex_tax_note_health():
    async def _run():
        a = VertexTaxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
