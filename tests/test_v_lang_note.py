import asyncio, os
import pytest
from picard.adapters.v_lang_note_adapter import VLangNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("V_LANG_TOKEN"),
    reason="V_LANG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("V_LANG_TOKEN"), reason="V_LANG_TOKEN not set")

def test_v_lang_note_round_trip():
    async def _run():
        a = VLangNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "v-lang-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("V_LANG_TOKEN"), reason="V_LANG_TOKEN not set")

def test_v_lang_note_health():
    async def _run():
        a = VLangNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
