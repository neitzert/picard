import asyncio, os
import pytest
from picard.adapters.node_flag_note_adapter import NodeFlagNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NODE_FLAG_TOKEN"),
    reason="NODE_FLAG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("NODE_FLAG_TOKEN"), reason="NODE_FLAG_TOKEN not set")

def test_node_flag_note_round_trip():
    async def _run():
        a = NodeFlagNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "node-flag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NODE_FLAG_TOKEN"), reason="NODE_FLAG_TOKEN not set")

def test_node_flag_note_health():
    async def _run():
        a = NodeFlagNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
