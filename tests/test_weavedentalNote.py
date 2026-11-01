import asyncio, os
import pytest
from picard.adapters.weavedentalNote_adapter import WeavedentalnoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WEAVEDENTALNOTE_TOKEN"),
    reason="WEAVEDENTALNOTE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WEAVEDENTALNOTE_TOKEN"), reason="WEAVEDENTALNOTE_TOKEN not set")


def test_weavedentalNote_round_trip():
    async def _run():
        a = WeavedentalnoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "weavedentalNote"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WEAVEDENTALNOTE_TOKEN"), reason="WEAVEDENTALNOTE_TOKEN not set")


def test_weavedentalNote_health():
    async def _run():
        a = WeavedentalnoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
