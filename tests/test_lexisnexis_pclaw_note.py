import asyncio, os
import pytest, pytest
from picard.adapters.lexisnexis_pclaw_note_adapter import LexisnexisPclawNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LEXISNEXIS_PCLAW_TOKEN"),
    reason="LEXISNEXIS_PCLAW_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LEXISNEXIS_PCLAW_TOKEN"), reason="LEXISNEXIS_PCLAW_TOKEN not set")


def test_lexisnexis_pclaw_note_round_trip():
    async def _run():
        a = LexisnexisPclawNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lexisnexis-pclaw-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LEXISNEXIS_PCLAW_TOKEN"), reason="LEXISNEXIS_PCLAW_TOKEN not set")


def test_lexisnexis_pclaw_note_health():
    async def _run():
        a = LexisnexisPclawNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LEXISNEXIS_PCLAW_TOKEN"), reason="LEXISNEXIS_PCLAW_TOKEN not set")


def test_lexisnexis_pclaw_note_list():
    async def _run():
        a = LexisnexisPclawNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "lexisnexis-pclaw-note" for r in chunks)
    asyncio.run(_run())
