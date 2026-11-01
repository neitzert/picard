import asyncio, os
import pytest
from picard.adapters.wav_bext_note_adapter import WavBextNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WAV_BEXT_NOTE_API_TOKEN"),
    reason="WAV_BEXT_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WAV_BEXT_NOTE_API_TOKEN"), reason="WAV_BEXT_NOTE_API_TOKEN not set")


def test_wav_bext_note_round_trip():
    async def _run():
        a = WavBextNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wav-bext-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WAV_BEXT_NOTE_API_TOKEN"), reason="WAV_BEXT_NOTE_API_TOKEN not set")


def test_wav_bext_note_health():
    async def _run():
        a = WavBextNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
