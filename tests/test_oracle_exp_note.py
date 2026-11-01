import asyncio, os
import pytest
from picard.adapters.oracle_exp_note_adapter import OracleExpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ORACLE_EXP_TOKEN"),
    reason="ORACLE_EXP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ORACLE_EXP_TOKEN"), reason="ORACLE_EXP_TOKEN not set")


def test_oracle_exp_note_round_trip():
    async def _run():
        a = OracleExpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "oracle-exp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ORACLE_EXP_TOKEN"), reason="ORACLE_EXP_TOKEN not set")


def test_oracle_exp_note_health():
    async def _run():
        a = OracleExpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
