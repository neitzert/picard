import asyncio, os
import pytest
from picard.adapters.limble_cmms_note_adapter import LimbleCmmsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LIMBLE_CMMS_TOKEN"),
    reason="LIMBLE_CMMS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LIMBLE_CMMS_TOKEN"), reason="LIMBLE_CMMS_TOKEN not set")

def test_limble_cmms_note_round_trip():
    async def _run():
        a = LimbleCmmsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "limble-cmms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LIMBLE_CMMS_TOKEN"), reason="LIMBLE_CMMS_TOKEN not set")

def test_limble_cmms_note_health():
    async def _run():
        a = LimbleCmmsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
