import asyncio, os
import pytest
from picard.adapters.er_studio_note_adapter import ErStudioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ER_STUDIO_TOKEN"),
    reason="ER_STUDIO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ER_STUDIO_TOKEN"), reason="ER_STUDIO_TOKEN not set")

def test_er_studio_note_round_trip():
    async def _run():
        a = ErStudioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "er-studio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ER_STUDIO_TOKEN"), reason="ER_STUDIO_TOKEN not set")

def test_er_studio_note_health():
    async def _run():
        a = ErStudioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
