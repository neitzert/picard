import asyncio, os
import pytest
from picard.adapters.neotalogic_note_adapter import NeotalogicNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEOTALOGIC_TOKEN"),
    reason="NEOTALOGIC_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("NEOTALOGIC_TOKEN"), reason="NEOTALOGIC_TOKEN not set")

def test_neotalogic_note_round_trip():
    async def _run():
        a = NeotalogicNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "neotalogic-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NEOTALOGIC_TOKEN"), reason="NEOTALOGIC_TOKEN not set")

def test_neotalogic_note_health():
    async def _run():
        a = NeotalogicNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
