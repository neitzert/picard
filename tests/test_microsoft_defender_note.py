import asyncio, os
import pytest
from picard.adapters.microsoft_defender_note_adapter import MicrosoftDefenderNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MICROSOFT_DEFENDER_TOKEN"),
    reason="MICROSOFT_DEFENDER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MICROSOFT_DEFENDER_TOKEN"), reason="MICROSOFT_DEFENDER_TOKEN not set")


def test_microsoft_defender_note_round_trip():
    async def _run():
        a = MicrosoftDefenderNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "microsoft-defender-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MICROSOFT_DEFENDER_TOKEN"), reason="MICROSOFT_DEFENDER_TOKEN not set")


def test_microsoft_defender_note_health():
    async def _run():
        a = MicrosoftDefenderNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
