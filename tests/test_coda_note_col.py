import asyncio, os
import pytest
from picard.adapters.coda_note_col_adapter import CodaNoteColAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CODA_COL_TOKEN"),
    reason="CODA_COL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CODA_COL_TOKEN"), reason="CODA_COL_TOKEN not set")


def test_coda_note_col_round_trip():
    async def _run():
        a = CodaNoteColAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "coda-note-col"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CODA_COL_TOKEN"), reason="CODA_COL_TOKEN not set")


def test_coda_note_col_health():
    async def _run():
        a = CodaNoteColAdapter()
        assert await a.health_check()
    asyncio.run(_run())
