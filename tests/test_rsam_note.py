import asyncio, os
import pytest
from picard.adapters.rsam_note_adapter import RsamNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RSAM_TOKEN"),
    reason="RSAM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("RSAM_TOKEN"), reason="RSAM_TOKEN not set")


def test_rsam_note_round_trip():
    async def _run():
        a = RsamNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rsam-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("RSAM_TOKEN"), reason="RSAM_TOKEN not set")


def test_rsam_note_health():
    async def _run():
        a = RsamNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
