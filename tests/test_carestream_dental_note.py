import asyncio, os
import pytest
from picard.adapters.carestream_dental_note_adapter import CarestreamDentalNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CARESTREAM_DENTAL_TOKEN"),
    reason="CARESTREAM_DENTAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CARESTREAM_DENTAL_TOKEN"), reason="CARESTREAM_DENTAL_TOKEN not set")


def test_carestream_dental_note_round_trip():
    async def _run():
        a = CarestreamDentalNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "carestream-dental-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CARESTREAM_DENTAL_TOKEN"), reason="CARESTREAM_DENTAL_TOKEN not set")


def test_carestream_dental_note_health():
    async def _run():
        a = CarestreamDentalNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
