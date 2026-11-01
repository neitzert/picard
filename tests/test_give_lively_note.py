import asyncio, os
import pytest
from picard.adapters.give_lively_note_adapter import GiveLivelyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GIVE_LIVELY_TOKEN"),
    reason="GIVE_LIVELY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GIVE_LIVELY_TOKEN"), reason="GIVE_LIVELY_TOKEN not set")


def test_give_lively_note_round_trip():
    async def _run():
        a = GiveLivelyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "give-lively-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GIVE_LIVELY_TOKEN"), reason="GIVE_LIVELY_TOKEN not set")


def test_give_lively_note_health():
    async def _run():
        a = GiveLivelyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
