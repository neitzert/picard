import asyncio, os
import pytest
from picard.adapters.youcanbook_me_note_adapter import YoucanbookMeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("YOUCANBOOK_ME_TOKEN"),
    reason="YOUCANBOOK_ME_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("YOUCANBOOK_ME_TOKEN"), reason="YOUCANBOOK_ME_TOKEN not set")


def test_youcanbook_me_note_round_trip():
    async def _run():
        a = YoucanbookMeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "youcanbook-me-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("YOUCANBOOK_ME_TOKEN"), reason="YOUCANBOOK_ME_TOKEN not set")


def test_youcanbook_me_note_health():
    async def _run():
        a = YoucanbookMeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
