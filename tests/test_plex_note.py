import asyncio, os
import pytest
from picard.adapters.plex_note_adapter import PlexNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PLEX_TOKEN"),
    reason="PLEX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PLEX_TOKEN"), reason="PLEX_TOKEN not set")


def test_plex_note_round_trip():
    async def _run():
        a = PlexNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "plex-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PLEX_TOKEN"), reason="PLEX_TOKEN not set")


def test_plex_note_health():
    async def _run():
        a = PlexNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
