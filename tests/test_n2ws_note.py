import asyncio, os
import pytest
from picard.adapters.n2ws_note_adapter import N2wsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("N2WS_TOKEN"),
    reason="N2WS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("N2WS_TOKEN"), reason="N2WS_TOKEN not set")


def test_n2ws_note_round_trip():
    async def _run():
        a = N2wsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "n2ws-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("N2WS_TOKEN"), reason="N2WS_TOKEN not set")


def test_n2ws_note_health():
    async def _run():
        a = N2wsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
