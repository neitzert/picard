import asyncio, os
import pytest
from picard.adapters.flowjo_note_adapter import FlowjoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FLOWJO_TOKEN"),
    reason="FLOWJO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FLOWJO_TOKEN"), reason="FLOWJO_TOKEN not set")


def test_flowjo_note_round_trip():
    async def _run():
        a = FlowjoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "flowjo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FLOWJO_TOKEN"), reason="FLOWJO_TOKEN not set")


def test_flowjo_note_health():
    async def _run():
        a = FlowjoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
