import asyncio, os
import pytest
from picard.adapters.pscad_note_adapter import PscadNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PSCAD_TOKEN"),
    reason="PSCAD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PSCAD_TOKEN"), reason="PSCAD_TOKEN not set")


def test_pscad_note_round_trip():
    async def _run():
        a = PscadNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pscad-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PSCAD_TOKEN"), reason="PSCAD_TOKEN not set")


def test_pscad_note_health():
    async def _run():
        a = PscadNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
