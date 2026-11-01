import asyncio, os
import pytest
from picard.adapters.basf_agro_note_adapter import BasfAgroNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BASF_AGRO_TOKEN"),
    reason="BASF_AGRO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("BASF_AGRO_TOKEN"), reason="BASF_AGRO_TOKEN not set")

def test_basf_agro_note_round_trip():
    async def _run():
        a = BasfAgroNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "basf-agro-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BASF_AGRO_TOKEN"), reason="BASF_AGRO_TOKEN not set")

def test_basf_agro_note_health():
    async def _run():
        a = BasfAgroNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
