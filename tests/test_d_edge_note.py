import asyncio, os
import pytest
from picard.adapters.d_edge_note_adapter import DEdgeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("D_EDGE_TOKEN"),
    reason="D_EDGE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("D_EDGE_TOKEN"), reason="D_EDGE_TOKEN not set")


def test_d_edge_note_round_trip():
    async def _run():
        a = DEdgeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "d-edge-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("D_EDGE_TOKEN"), reason="D_EDGE_TOKEN not set")


def test_d_edge_note_health():
    async def _run():
        a = DEdgeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
