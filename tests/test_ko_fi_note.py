import asyncio, os
import pytest
from picard.adapters.ko_fi_note_adapter import KoFiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KO_FI_TOKEN"),
    reason="KO_FI_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("KO_FI_TOKEN"), reason="KO_FI_TOKEN not set")

def test_ko_fi_note_round_trip():
    async def _run():
        a = KoFiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ko-fi-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("KO_FI_TOKEN"), reason="KO_FI_TOKEN not set")

def test_ko_fi_note_health():
    async def _run():
        a = KoFiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
