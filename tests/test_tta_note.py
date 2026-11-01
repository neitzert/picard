import asyncio, os
import pytest
from picard.adapters.tta_note_adapter import TtaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TTA_TOKEN"),
    reason="TTA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TTA_TOKEN"), reason="TTA_TOKEN not set")


def test_tta_note_round_trip():
    async def _run():
        a = TtaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tta-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TTA_TOKEN"), reason="TTA_TOKEN not set")


def test_tta_note_health():
    async def _run():
        a = TtaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
