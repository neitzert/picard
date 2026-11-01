import asyncio, os
import pytest
from picard.adapters.mssql_bcp_note_adapter import MssqlBcpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MSSQL_BCP_TOKEN"),
    reason="MSSQL_BCP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MSSQL_BCP_TOKEN"), reason="MSSQL_BCP_TOKEN not set")


def test_mssql_bcp_note_round_trip():
    async def _run():
        a = MssqlBcpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mssql-bcp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MSSQL_BCP_TOKEN"), reason="MSSQL_BCP_TOKEN not set")


def test_mssql_bcp_note_health():
    async def _run():
        a = MssqlBcpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
