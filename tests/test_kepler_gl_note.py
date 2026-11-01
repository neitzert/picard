import asyncio, os
import pytest
from picard.adapters.kepler_gl_note_adapter import KeplerGlNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KEPLER_GL_TOKEN"),
    reason="KEPLER_GL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KEPLER_GL_TOKEN"), reason="KEPLER_GL_TOKEN not set")


def test_kepler_gl_note_round_trip():
    async def _run():
        a = KeplerGlNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kepler-gl-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KEPLER_GL_TOKEN"), reason="KEPLER_GL_TOKEN not set")


def test_kepler_gl_note_health():
    async def _run():
        a = KeplerGlNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
