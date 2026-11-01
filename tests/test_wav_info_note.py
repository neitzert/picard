import asyncio, os
import pytest
from picard.adapters.wav_info_note_adapter import WavInfoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WAV_INFO_NOTE_API_TOKEN"),
    reason="WAV_INFO_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WAV_INFO_NOTE_API_TOKEN"), reason="WAV_INFO_NOTE_API_TOKEN not set")


def test_wav_info_note_round_trip():
    async def _run():
        a = WavInfoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wav-info-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WAV_INFO_NOTE_API_TOKEN"), reason="WAV_INFO_NOTE_API_TOKEN not set")


def test_wav_info_note_health():
    async def _run():
        a = WavInfoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
