import asyncio, os
import pytest
from picard.adapters.old_dominion_note_adapter import OldDominionNoteAdapter


@pytest.mark.skipif(not os.getenv("OLD_DOMINION_TOKEN"), reason="OLD_DOMINION_TOKEN not set")


def test_old_dominion_note_round_trip():
    async def _run():
        a = OldDominionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "old-dominion-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OLD_DOMINION_TOKEN"), reason="OLD_DOMINION_TOKEN not set")


def test_old_dominion_note_health():
    async def _run():
        a = OldDominionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
