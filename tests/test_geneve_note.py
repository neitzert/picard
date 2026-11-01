import asyncio, os
import pytest
from picard.adapters.geneve_note_adapter import GeneveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GENEVE_TOKEN"),
    reason="GENEVE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GENEVE_TOKEN"), reason="GENEVE_TOKEN not set")


def test_geneve_note_round_trip():
    async def _run():
        a = GeneveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "geneve-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GENEVE_TOKEN"), reason="GENEVE_TOKEN not set")


def test_geneve_note_health():
    async def _run():
        a = GeneveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
