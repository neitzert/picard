import asyncio, os
import pytest
from picard.adapters.ezee_absolute_note_adapter import EzeeAbsoluteNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EZEE_ABSOLUTE_TOKEN"),
    reason="EZEE_ABSOLUTE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("EZEE_ABSOLUTE_TOKEN"), reason="EZEE_ABSOLUTE_TOKEN not set")

def test_ezee_absolute_note_round_trip():
    async def _run():
        a = EzeeAbsoluteNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ezee-absolute-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("EZEE_ABSOLUTE_TOKEN"), reason="EZEE_ABSOLUTE_TOKEN not set")

def test_ezee_absolute_note_health():
    async def _run():
        a = EzeeAbsoluteNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
