import asyncio, os
import pytest
from picard.adapters.milenium_note_adapter import MileniumNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MILENIUM_TOKEN"),
    reason="MILENIUM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MILENIUM_TOKEN"), reason="MILENIUM_TOKEN not set")


def test_milenium_note_round_trip():
    async def _run():
        a = MileniumNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "milenium-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MILENIUM_TOKEN"), reason="MILENIUM_TOKEN not set")


def test_milenium_note_health():
    async def _run():
        a = MileniumNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
