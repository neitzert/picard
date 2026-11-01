import asyncio, os
import pytest
from picard.adapters.sqlite_user_note_adapter import SqliteUserNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SQLITE_USER_TOKEN"),
    reason="SQLITE_USER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SQLITE_USER_TOKEN"), reason="SQLITE_USER_TOKEN not set")


def test_sqlite_user_note_round_trip():
    async def _run():
        a = SqliteUserNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sqlite-user-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SQLITE_USER_TOKEN"), reason="SQLITE_USER_TOKEN not set")


def test_sqlite_user_note_health():
    async def _run():
        a = SqliteUserNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
