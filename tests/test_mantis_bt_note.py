import asyncio, os
import pytest
from picard.adapters.mantis_bt_note_adapter import MantisBtNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MANTIS_BT_TOKEN"),
    reason="MANTIS_BT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MANTIS_BT_TOKEN"), reason="MANTIS_BT_TOKEN not set")

def test_mantis_bt_note_round_trip():
    async def _run():
        a = MantisBtNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mantis-bt-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MANTIS_BT_TOKEN"), reason="MANTIS_BT_TOKEN not set")

def test_mantis_bt_note_health():
    async def _run():
        a = MantisBtNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
