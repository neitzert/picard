import asyncio, os
import pytest
from picard.adapters.catalyst_cs_note_adapter import CatalystCsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CATALYST_CS_TOKEN"),
    reason="CATALYST_CS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CATALYST_CS_TOKEN"), reason="CATALYST_CS_TOKEN not set")

def test_catalyst_cs_note_round_trip():
    async def _run():
        a = CatalystCsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "catalyst-cs-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CATALYST_CS_TOKEN"), reason="CATALYST_CS_TOKEN not set")

def test_catalyst_cs_note_health():
    async def _run():
        a = CatalystCsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
