import asyncio, os
import pytest
from picard.adapters.rethinkdb_note_adapter import RethinkdbNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RETHINKDB_HOST"),
    reason="RETHINKDB_HOST not set",
)



@pytest.mark.skipif(not os.getenv("RETHINKDB_TOKEN"), reason="RETHINKDB_TOKEN not set")


def test_rethinkdb_note_round_trip():
    async def _run():
        a = RethinkdbNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rethinkdb-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("RETHINKDB_TOKEN"), reason="RETHINKDB_TOKEN not set")


def test_rethinkdb_note_health():
    async def _run():
        a = RethinkdbNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
