import asyncio, os
import pytest
from picard.adapters.dxf_note_adapter import DxfNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DXF_TOKEN"),
    reason="DXF_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DXF_TOKEN"), reason="DXF_TOKEN not set")


def test_dxf_note_round_trip():
    async def _run():
        a = DxfNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dxf-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DXF_TOKEN"), reason="DXF_TOKEN not set")


def test_dxf_note_health():
    async def _run():
        a = DxfNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
