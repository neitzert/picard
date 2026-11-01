import asyncio, os
import pytest
from picard.adapters.tyler_munis_note_adapter import TylerMunisNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TYLER_MUNIS_TOKEN"),
    reason="TYLER_MUNIS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("TYLER_MUNIS_TOKEN"), reason="TYLER_MUNIS_TOKEN not set")

def test_tyler_munis_note_round_trip():
    async def _run():
        a = TylerMunisNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tyler-munis-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("TYLER_MUNIS_TOKEN"), reason="TYLER_MUNIS_TOKEN not set")

def test_tyler_munis_note_health():
    async def _run():
        a = TylerMunisNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
