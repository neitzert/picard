import asyncio, os
import pytest
from picard.adapters.galvanize_note_adapter import GalvanizeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GALVANIZE_TOKEN"),
    reason="GALVANIZE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GALVANIZE_TOKEN"), reason="GALVANIZE_TOKEN not set")


def test_galvanize_note_round_trip():
    async def _run():
        a = GalvanizeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "galvanize-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GALVANIZE_TOKEN"), reason="GALVANIZE_TOKEN not set")


def test_galvanize_note_health():
    async def _run():
        a = GalvanizeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
