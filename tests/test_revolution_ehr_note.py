import asyncio, os
import pytest
from picard.adapters.revolution_ehr_note_adapter import RevolutionEhrNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("REVOLUTION_EHR_TOKEN"),
    reason="REVOLUTION_EHR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("REVOLUTION_EHR_TOKEN"), reason="REVOLUTION_EHR_TOKEN not set")


def test_revolution_ehr_note_round_trip():
    async def _run():
        a = RevolutionEhrNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "revolution-ehr-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("REVOLUTION_EHR_TOKEN"), reason="REVOLUTION_EHR_TOKEN not set")


def test_revolution_ehr_note_health():
    async def _run():
        a = RevolutionEhrNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
