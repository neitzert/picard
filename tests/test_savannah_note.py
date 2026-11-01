import asyncio, os
import pytest
from picard.adapters.savannah_note_adapter import SavannahNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAVANNAH_TOKEN"),
    reason="SAVANNAH_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SAVANNAH_TOKEN"), reason="SAVANNAH_TOKEN not set")


def test_savannah_note_round_trip():
    async def _run():
        a = SavannahNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "savannah-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAVANNAH_TOKEN"), reason="SAVANNAH_TOKEN not set")


def test_savannah_note_health():
    async def _run():
        a = SavannahNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
