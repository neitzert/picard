import asyncio, os
import pytest
from picard.adapters.paperless_parts_note_adapter import PaperlessPartsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAPERLESS_PARTS_TOKEN"),
    reason="PAPERLESS_PARTS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PAPERLESS_PARTS_TOKEN"), reason="PAPERLESS_PARTS_TOKEN not set")


def test_paperless_parts_note_round_trip():
    async def _run():
        a = PaperlessPartsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "paperless-parts-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PAPERLESS_PARTS_TOKEN"), reason="PAPERLESS_PARTS_TOKEN not set")


def test_paperless_parts_note_health():
    async def _run():
        a = PaperlessPartsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
