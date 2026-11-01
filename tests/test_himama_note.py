import asyncio, os
import pytest
from picard.adapters.himama_note_adapter import HimamaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HIMAMA_TOKEN"),
    reason="HIMAMA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HIMAMA_TOKEN"), reason="HIMAMA_TOKEN not set")


def test_himama_note_round_trip():
    async def _run():
        a = HimamaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "himama-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HIMAMA_TOKEN"), reason="HIMAMA_TOKEN not set")


def test_himama_note_health():
    async def _run():
        a = HimamaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
