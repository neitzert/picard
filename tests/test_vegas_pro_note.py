import asyncio, os
import pytest
from picard.adapters.vegas_pro_note_adapter import VegasProNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VEGAS_PRO_TOKEN"),
    reason="VEGAS_PRO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VEGAS_PRO_TOKEN"), reason="VEGAS_PRO_TOKEN not set")


def test_vegas_pro_note_round_trip():
    async def _run():
        a = VegasProNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vegas-pro-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VEGAS_PRO_TOKEN"), reason="VEGAS_PRO_TOKEN not set")


def test_vegas_pro_note_health():
    async def _run():
        a = VegasProNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
