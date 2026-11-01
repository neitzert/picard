import asyncio, os
import pytest
from picard.adapters.wav_cue_note_adapter import WavCueNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WAV_CUE_NOTE_API_TOKEN"),
    reason="WAV_CUE_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WAV_CUE_NOTE_API_TOKEN"), reason="WAV_CUE_NOTE_API_TOKEN not set")


def test_wav_cue_note_round_trip():
    async def _run():
        a = WavCueNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wav-cue-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WAV_CUE_NOTE_API_TOKEN"), reason="WAV_CUE_NOTE_API_TOKEN not set")


def test_wav_cue_note_health():
    async def _run():
        a = WavCueNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
