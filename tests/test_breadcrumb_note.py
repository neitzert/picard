import asyncio, os
import pytest
from picard.adapters.breadcrumb_note_adapter import BreadcrumbNoteAdapter


@pytest.mark.skipif(not os.getenv("BREADCRUMB_TOKEN"), reason="BREADCRUMB_TOKEN not set")


def test_breadcrumb_note_round_trip():
    async def _run():
        a = BreadcrumbNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "breadcrumb-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BREADCRUMB_TOKEN"), reason="BREADCRUMB_TOKEN not set")


def test_breadcrumb_note_health():
    async def _run():
        a = BreadcrumbNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
