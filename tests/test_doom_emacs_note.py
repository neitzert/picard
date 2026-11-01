import asyncio, os
import pytest
from picard.adapters.doom_emacs_note_adapter import DoomEmacsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DOOM_EMACS_NOTE_API_TOKEN"),
    reason="DOOM_EMACS_NOTE_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DOOM_EMACS_NOTE_API_TOKEN"), reason="DOOM_EMACS_NOTE_API_TOKEN not set")

def test_doom_emacs_note_round_trip():
    async def _run():
        a = DoomEmacsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "doom-emacs-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DOOM_EMACS_NOTE_API_TOKEN"), reason="DOOM_EMACS_NOTE_API_TOKEN not set")

def test_doom_emacs_note_health():
    async def _run():
        a = DoomEmacsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
