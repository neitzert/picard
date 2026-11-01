import asyncio, os
import pytest
from picard.adapters.glowroot_note_adapter import GlowrootNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GLOWROOT_TOKEN"),
    reason="GLOWROOT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GLOWROOT_TOKEN"), reason="GLOWROOT_TOKEN not set")


def test_glowroot_note_round_trip():
    async def _run():
        a = GlowrootNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "glowroot-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GLOWROOT_TOKEN"), reason="GLOWROOT_TOKEN not set")


def test_glowroot_note_health():
    async def _run():
        a = GlowrootNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
