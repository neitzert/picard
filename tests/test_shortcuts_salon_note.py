import asyncio, os
import pytest
from picard.adapters.shortcuts_salon_note_adapter import ShortcutsSalonNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SHORTCUTS_SALON_TOKEN"),
    reason="SHORTCUTS_SALON_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SHORTCUTS_SALON_TOKEN"), reason="SHORTCUTS_SALON_TOKEN not set")


def test_shortcuts_salon_note_round_trip():
    async def _run():
        a = ShortcutsSalonNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "shortcuts-salon-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SHORTCUTS_SALON_TOKEN"), reason="SHORTCUTS_SALON_TOKEN not set")


def test_shortcuts_salon_note_health():
    async def _run():
        a = ShortcutsSalonNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
