import asyncio, os
import pytest
from picard.adapters.salon_iris_note_adapter import SalonIrisNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SALON_IRIS_TOKEN"),
    reason="SALON_IRIS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SALON_IRIS_TOKEN"), reason="SALON_IRIS_TOKEN not set")


def test_salon_iris_note_round_trip():
    async def _run():
        a = SalonIrisNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "salon-iris-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SALON_IRIS_TOKEN"), reason="SALON_IRIS_TOKEN not set")


def test_salon_iris_note_health():
    async def _run():
        a = SalonIrisNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
