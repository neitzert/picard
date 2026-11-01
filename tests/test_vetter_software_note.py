import asyncio, os
import pytest
from picard.adapters.vetter_software_note_adapter import VetterSoftwareNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VETTER_SOFTWARE_TOKEN"),
    reason="VETTER_SOFTWARE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("VETTER_SOFTWARE_TOKEN"), reason="VETTER_SOFTWARE_TOKEN not set")

def test_vetter_software_note_round_trip():
    async def _run():
        a = VetterSoftwareNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vetter-software-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("VETTER_SOFTWARE_TOKEN"), reason="VETTER_SOFTWARE_TOKEN not set")

def test_vetter_software_note_health():
    async def _run():
        a = VetterSoftwareNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
