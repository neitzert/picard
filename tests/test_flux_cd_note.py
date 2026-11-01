import asyncio, os
import pytest
from picard.adapters.flux_cd_note_adapter import FluxCdNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FLUX_CD_TOKEN"),
    reason="FLUX_CD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FLUX_CD_TOKEN"), reason="FLUX_CD_TOKEN not set")

def test_flux_cd_note_round_trip():
    async def _run():
        a = FluxCdNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "flux-cd-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FLUX_CD_TOKEN"), reason="FLUX_CD_TOKEN not set")

def test_flux_cd_note_health():
    async def _run():
        a = FluxCdNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
