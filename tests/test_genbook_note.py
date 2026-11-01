import asyncio, os
import pytest
from picard.adapters.genbook_note_adapter import GenbookNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GENBOOK_TOKEN"),
    reason="GENBOOK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GENBOOK_TOKEN"), reason="GENBOOK_TOKEN not set")


def test_genbook_note_round_trip():
    async def _run():
        a = GenbookNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "genbook-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GENBOOK_TOKEN"), reason="GENBOOK_TOKEN not set")


def test_genbook_note_health():
    async def _run():
        a = GenbookNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
