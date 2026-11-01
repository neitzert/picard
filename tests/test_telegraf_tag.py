import asyncio, os
import pytest
from picard.adapters.telegraf_tag_adapter import TelegrafTagAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TELEGRAF_TAG_TOKEN"),
    reason="TELEGRAF_TAG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TELEGRAF_TAG_TOKEN"), reason="TELEGRAF_TAG_TOKEN not set")


def test_telegraf_tag_round_trip():
    async def _run():
        a = TelegrafTagAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "telegraf-tag"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TELEGRAF_TAG_TOKEN"), reason="TELEGRAF_TAG_TOKEN not set")


def test_telegraf_tag_health():
    async def _run():
        a = TelegrafTagAdapter()
        assert await a.health_check()
    asyncio.run(_run())
