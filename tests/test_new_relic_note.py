import asyncio, os
import pytest
from picard.adapters.new_relic_note_adapter import NewRelicNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEW_RELIC_TOKEN"),
    reason="NEW_RELIC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NEW_RELIC_TOKEN"), reason="NEW_RELIC_TOKEN not set")


def test_new_relic_note_round_trip():
    async def _run():
        a = NewRelicNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "new-relic-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NEW_RELIC_TOKEN"), reason="NEW_RELIC_TOKEN not set")


def test_new_relic_note_health():
    async def _run():
        a = NewRelicNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
