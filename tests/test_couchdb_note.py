import asyncio, os
import pytest
from picard.adapters.couchdb_note_adapter import CouchdbNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COUCHDB_URL"),
    reason="COUCHDB_URL not set",
)



@pytest.mark.skipif(not os.getenv("COUCHDB_TOKEN"), reason="COUCHDB_TOKEN not set")


def test_couchdb_note_round_trip():
    async def _run():
        a = CouchdbNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "couchdb-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COUCHDB_TOKEN"), reason="COUCHDB_TOKEN not set")


def test_couchdb_note_health():
    async def _run():
        a = CouchdbNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
