import asyncio, os
import pytest
from picard.adapters.sentinel_one_note_adapter import SentinelOneNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SENTINEL_ONE_TOKEN"),
    reason="SENTINEL_ONE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SENTINEL_ONE_TOKEN"), reason="SENTINEL_ONE_TOKEN not set")


def test_sentinel_one_note_round_trip():
    async def _run():
        a = SentinelOneNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sentinel-one-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SENTINEL_ONE_TOKEN"), reason="SENTINEL_ONE_TOKEN not set")


def test_sentinel_one_note_health():
    async def _run():
        a = SentinelOneNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
