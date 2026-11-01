import asyncio, os
import pytest
from picard.adapters.sam_template_note_adapter import SamTemplateNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAM_TEMPLATE_TOKEN"),
    reason="SAM_TEMPLATE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SAM_TEMPLATE_TOKEN"), reason="SAM_TEMPLATE_TOKEN not set")


def test_sam_template_note_round_trip():
    async def _run():
        a = SamTemplateNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sam-template-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAM_TEMPLATE_TOKEN"), reason="SAM_TEMPLATE_TOKEN not set")


def test_sam_template_note_health():
    async def _run():
        a = SamTemplateNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
