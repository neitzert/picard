import asyncio, os
import pytest
from picard.adapters.ts_pat_note_adapter import TsPatNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TS_PAT_TOKEN"),
    reason="TS_PAT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TS_PAT_TOKEN"), reason="TS_PAT_TOKEN not set")


def test_ts_pat_note_round_trip():
    async def _run():
        a = TsPatNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ts-pat-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TS_PAT_TOKEN"), reason="TS_PAT_TOKEN not set")


def test_ts_pat_note_health():
    async def _run():
        a = TsPatNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
