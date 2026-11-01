import asyncio, os
import pytest
from picard.adapters.pool4tool_note_adapter import Pool4toolNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("POOL4TOOL_TOKEN"),
    reason="POOL4TOOL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("POOL4TOOL_TOKEN"), reason="POOL4TOOL_TOKEN not set")


def test_pool4tool_note_round_trip():
    async def _run():
        a = Pool4toolNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pool4tool-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("POOL4TOOL_TOKEN"), reason="POOL4TOOL_TOKEN not set")


def test_pool4tool_note_health():
    async def _run():
        a = Pool4toolNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
