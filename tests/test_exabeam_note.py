import asyncio, os
import pytest
from picard.adapters.exabeam_note_adapter import ExabeamNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EXABEAM_TOKEN"),
    reason="EXABEAM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EXABEAM_TOKEN"), reason="EXABEAM_TOKEN not set")


def test_exabeam_note_round_trip():
    async def _run():
        a = ExabeamNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "exabeam-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EXABEAM_TOKEN"), reason="EXABEAM_TOKEN not set")


def test_exabeam_note_health():
    async def _run():
        a = ExabeamNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
