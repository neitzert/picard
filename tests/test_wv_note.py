import asyncio, os
import pytest
from picard.adapters.wv_note_adapter import WvNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WV_TOKEN"),
    reason="WV_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WV_TOKEN"), reason="WV_TOKEN not set")


def test_wv_note_round_trip():
    async def _run():
        a = WvNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wv-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WV_TOKEN"), reason="WV_TOKEN not set")


def test_wv_note_health():
    async def _run():
        a = WvNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
