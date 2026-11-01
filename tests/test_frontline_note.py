import asyncio, os
import pytest, pytest
from picard.adapters.frontline_note_adapter import FrontlineNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FRONTLINE_TOKEN"),
    reason="FRONTLINE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FRONTLINE_TOKEN"), reason="FRONTLINE_TOKEN not set")


def test_frontline_note_round_trip():
    async def _run():
        a = FrontlineNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "frontline-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FRONTLINE_TOKEN"), reason="FRONTLINE_TOKEN not set")


def test_frontline_note_health():
    async def _run():
        a = FrontlineNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FRONTLINE_TOKEN"), reason="FRONTLINE_TOKEN not set")


def test_frontline_note_list():
    async def _run():
        a = FrontlineNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "frontline-note" for r in chunks)
    asyncio.run(_run())
