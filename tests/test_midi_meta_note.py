import asyncio, os
import pytest
from picard.adapters.midi_meta_note_adapter import MidiMetaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MIDI_META_TOKEN"),
    reason="MIDI_META_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MIDI_META_TOKEN"), reason="MIDI_META_TOKEN not set")


def test_midi_meta_note_round_trip():
    async def _run():
        a = MidiMetaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "midi-meta-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MIDI_META_TOKEN"), reason="MIDI_META_TOKEN not set")


def test_midi_meta_note_health():
    async def _run():
        a = MidiMetaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
