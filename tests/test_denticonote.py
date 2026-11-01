import asyncio, os
import pytest
from picard.adapters.denticonote_adapter import DenticonoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DENTICONOTE_TOKEN"),
    reason="DENTICONOTE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DENTICONOTE_TOKEN"), reason="DENTICONOTE_TOKEN not set")


def test_denticonote_round_trip():
    async def _run():
        a = DenticonoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "denticonote"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DENTICONOTE_TOKEN"), reason="DENTICONOTE_TOKEN not set")


def test_denticonote_health():
    async def _run():
        a = DenticonoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
