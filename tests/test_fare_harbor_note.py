import asyncio, os
import pytest
from picard.adapters.fare_harbor_note_adapter import FareHarborNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FARE_HARBOR_TOKEN"),
    reason="FARE_HARBOR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FARE_HARBOR_TOKEN"), reason="FARE_HARBOR_TOKEN not set")


def test_fare_harbor_note_round_trip():
    async def _run():
        a = FareHarborNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fare-harbor-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FARE_HARBOR_TOKEN"), reason="FARE_HARBOR_TOKEN not set")


def test_fare_harbor_note_health():
    async def _run():
        a = FareHarborNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
