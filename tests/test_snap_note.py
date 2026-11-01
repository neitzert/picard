import asyncio, os
import pytest
from picard.adapters.snap_note_adapter import SnapNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SNAP_TOKEN"),
    reason="SNAP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SNAP_TOKEN"), reason="SNAP_TOKEN not set")


def test_snap_note_round_trip():
    async def _run():
        a = SnapNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "snap-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SNAP_TOKEN"), reason="SNAP_TOKEN not set")


def test_snap_note_health():
    async def _run():
        a = SnapNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
