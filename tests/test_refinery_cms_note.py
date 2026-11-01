import asyncio, os
import pytest
from picard.adapters.refinery_cms_note_adapter import RefineryCmsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("REFINERY_CMS_TOKEN"),
    reason="REFINERY_CMS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("REFINERY_CMS_TOKEN"), reason="REFINERY_CMS_TOKEN not set")

def test_refinery_cms_note_round_trip():
    async def _run():
        a = RefineryCmsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "refinery-cms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("REFINERY_CMS_TOKEN"), reason="REFINERY_CMS_TOKEN not set")

def test_refinery_cms_note_health():
    async def _run():
        a = RefineryCmsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
