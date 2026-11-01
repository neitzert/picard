import asyncio, os
import pytest
from picard.adapters.couchbase_note_adapter import CouchbaseNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HBASE_HOST"),
    reason="HBASE_HOST not set",
)



@pytest.mark.skipif(not os.getenv("COUCHBASE_TOKEN"), reason="COUCHBASE_TOKEN not set")


def test_couchbase_note_round_trip():
    async def _run():
        a = CouchbaseNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "couchbase-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COUCHBASE_TOKEN"), reason="COUCHBASE_TOKEN not set")


def test_couchbase_note_health():
    async def _run():
        a = CouchbaseNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
