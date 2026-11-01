import asyncio, os
import pytest
from picard.adapters.opengraph_note_adapter import OpengraphNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OPENGRAPH_TOKEN"),
    reason="OPENGRAPH_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OPENGRAPH_TOKEN"), reason="OPENGRAPH_TOKEN not set")


def test_opengraph_note_round_trip():
    async def _run():
        a = OpengraphNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "opengraph-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OPENGRAPH_TOKEN"), reason="OPENGRAPH_TOKEN not set")


def test_opengraph_note_health():
    async def _run():
        a = OpengraphNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
