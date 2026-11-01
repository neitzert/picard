import asyncio, os
import pytest
from picard.adapters.zwave_note_adapter import ZwaveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZWAVE_PORT"),
    reason="ZWAVE_PORT not set",
)



@pytest.mark.skipif(not os.getenv("ZWAVE_TOKEN"), reason="ZWAVE_TOKEN not set")


def test_zwave_note_round_trip():
    async def _run():
        a = ZwaveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zwave-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZWAVE_TOKEN"), reason="ZWAVE_TOKEN not set")


def test_zwave_note_health():
    async def _run():
        a = ZwaveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
