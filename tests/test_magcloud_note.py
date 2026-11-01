import asyncio, os
import pytest
from picard.adapters.magcloud_note_adapter import MagcloudNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MAGCLOUD_TOKEN"),
    reason="MAGCLOUD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MAGCLOUD_TOKEN"), reason="MAGCLOUD_TOKEN not set")

def test_magcloud_note_round_trip():
    async def _run():
        a = MagcloudNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "magcloud-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MAGCLOUD_TOKEN"), reason="MAGCLOUD_TOKEN not set")

def test_magcloud_note_health():
    async def _run():
        a = MagcloudNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
