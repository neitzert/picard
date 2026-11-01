import asyncio, os
import pytest
from picard.adapters.informix_note_adapter import InformixNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INFORMIX_TOKEN"),
    reason="INFORMIX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("INFORMIX_TOKEN"), reason="INFORMIX_TOKEN not set")


def test_informix_note_round_trip():
    async def _run():
        a = InformixNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "informix-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("INFORMIX_TOKEN"), reason="INFORMIX_TOKEN not set")


def test_informix_note_health():
    async def _run():
        a = InformixNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
