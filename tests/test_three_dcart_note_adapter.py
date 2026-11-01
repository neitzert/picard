import asyncio, os
import pytest
from picard.adapters.three_dcart_note_adapter import ThreeDcartNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("THREE_DCART_TOKEN"),
    reason="THREE_DCART_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("THREE_DCART_TOKEN"), reason="THREE_DCART_TOKEN not set")


def test_three_dcart_note_round_trip():
    async def _run():
        a = ThreeDcartNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "three-dcart-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("THREE_DCART_TOKEN"), reason="THREE_DCART_TOKEN not set")


def test_three_dcart_note_health():
    async def _run():
        a = ThreeDcartNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
