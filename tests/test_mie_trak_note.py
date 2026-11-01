import asyncio, os
import pytest
from picard.adapters.mie_trak_note_adapter import MieTrakNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MIE_TRAK_TOKEN"),
    reason="MIE_TRAK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MIE_TRAK_TOKEN"), reason="MIE_TRAK_TOKEN not set")


def test_mie_trak_note_round_trip():
    async def _run():
        a = MieTrakNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mie-trak-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MIE_TRAK_TOKEN"), reason="MIE_TRAK_TOKEN not set")


def test_mie_trak_note_health():
    async def _run():
        a = MieTrakNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
