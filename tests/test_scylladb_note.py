import asyncio, os
import pytest
from picard.adapters.scylladb_note_adapter import ScylladbNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SCYLLA_HOST"),
    reason="SCYLLA_HOST not set",
)



@pytest.mark.skipif(not os.getenv("SCYLLADB_TOKEN"), reason="SCYLLADB_TOKEN not set")


def test_scylladb_note_round_trip():
    async def _run():
        a = ScylladbNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "scylladb-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SCYLLADB_TOKEN"), reason="SCYLLADB_TOKEN not set")


def test_scylladb_note_health():
    async def _run():
        a = ScylladbNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
