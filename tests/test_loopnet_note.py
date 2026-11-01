import asyncio, os
import pytest
from picard.adapters.loopnet_note_adapter import LoopnetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LOOPNET_TOKEN"),
    reason="LOOPNET_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LOOPNET_TOKEN"), reason="LOOPNET_TOKEN not set")


def test_loopnet_note_round_trip():
    async def _run():
        a = LoopnetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "loopnet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LOOPNET_TOKEN"), reason="LOOPNET_TOKEN not set")


def test_loopnet_note_health():
    async def _run():
        a = LoopnetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
