import asyncio, os
import pytest
from picard.adapters.pg_dump_note_adapter import PgDumpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PG_DUMP_TOKEN"),
    reason="PG_DUMP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PG_DUMP_TOKEN"), reason="PG_DUMP_TOKEN not set")


def test_pg_dump_note_round_trip():
    async def _run():
        a = PgDumpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pg-dump-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PG_DUMP_TOKEN"), reason="PG_DUMP_TOKEN not set")


def test_pg_dump_note_health():
    async def _run():
        a = PgDumpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
