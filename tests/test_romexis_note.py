import asyncio, os
import pytest
from picard.adapters.romexis_note_adapter import RomexisNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ROMEXIS_TOKEN"),
    reason="ROMEXIS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ROMEXIS_TOKEN"), reason="ROMEXIS_TOKEN not set")


def test_romexis_note_round_trip():
    async def _run():
        a = RomexisNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "romexis-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ROMEXIS_TOKEN"), reason="ROMEXIS_TOKEN not set")


def test_romexis_note_health():
    async def _run():
        a = RomexisNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
