import asyncio, os
import pytest
from picard.adapters.neon_db_note_adapter import NeonDbNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEON_DB_TOKEN"),
    reason="NEON_DB_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NEON_DB_TOKEN"), reason="NEON_DB_TOKEN not set")


def test_neon_db_note_round_trip():
    async def _run():
        a = NeonDbNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "neon-db-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NEON_DB_TOKEN"), reason="NEON_DB_TOKEN not set")


def test_neon_db_note_health():
    async def _run():
        a = NeonDbNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
