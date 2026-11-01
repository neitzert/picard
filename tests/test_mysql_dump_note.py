import asyncio, os
import pytest
from picard.adapters.mysql_dump_note_adapter import MysqlDumpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MYSQL_HOST"),
    reason="MYSQL_HOST not set",
)



@pytest.mark.skipif(not os.getenv("MYSQL_DUMP_TOKEN"), reason="MYSQL_DUMP_TOKEN not set")


def test_mysql_dump_note_round_trip():
    async def _run():
        a = MysqlDumpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mysql-dump-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MYSQL_DUMP_TOKEN"), reason="MYSQL_DUMP_TOKEN not set")


def test_mysql_dump_note_health():
    async def _run():
        a = MysqlDumpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
