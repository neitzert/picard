import asyncio, os
import pytest
from picard.adapters.http_prefer_header_adapter import HttpPreferHeaderAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HTTP_PREFER_HEADER_TOKEN"),
    reason="HTTP_PREFER_HEADER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HTTP_PREFER_HEADER_TOKEN"), reason="HTTP_PREFER_HEADER_TOKEN not set")


def test_http_prefer_header_round_trip():
    async def _run():
        a = HttpPreferHeaderAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "http-prefer-header"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HTTP_PREFER_HEADER_TOKEN"), reason="HTTP_PREFER_HEADER_TOKEN not set")


def test_http_prefer_header_health():
    async def _run():
        a = HttpPreferHeaderAdapter()
        assert await a.health_check()
    asyncio.run(_run())
