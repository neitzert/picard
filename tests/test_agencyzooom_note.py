import asyncio, os
import pytest
from picard.adapters.agencyzooom_note_adapter import AgencyzooomNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AGENCYZOOOM_TOKEN"),
    reason="AGENCYZOOOM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AGENCYZOOOM_TOKEN"), reason="AGENCYZOOOM_TOKEN not set")


def test_agencyzooom_note_round_trip():
    async def _run():
        a = AgencyzooomNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "agencyzooom-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AGENCYZOOOM_TOKEN"), reason="AGENCYZOOOM_TOKEN not set")


def test_agencyzooom_note_health():
    async def _run():
        a = AgencyzooomNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
