import asyncio, os
import pytest
from picard.adapters.agilent_masshunter_note_adapter import AgilentMasshunterNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AGILENT_MASSHUNTER_TOKEN"),
    reason="AGILENT_MASSHUNTER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AGILENT_MASSHUNTER_TOKEN"), reason="AGILENT_MASSHUNTER_TOKEN not set")


def test_agilent_masshunter_note_round_trip():
    async def _run():
        a = AgilentMasshunterNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "agilent-masshunter-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AGILENT_MASSHUNTER_TOKEN"), reason="AGILENT_MASSHUNTER_TOKEN not set")


def test_agilent_masshunter_note_health():
    async def _run():
        a = AgilentMasshunterNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
