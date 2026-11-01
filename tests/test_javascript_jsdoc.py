import asyncio, os
import pytest
from picard.adapters.javascript_jsdoc_adapter import JavascriptJsdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JAVASCRIPT_JSDOC_TOKEN"),
    reason="JAVASCRIPT_JSDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JAVASCRIPT_JSDOC_TOKEN"), reason="JAVASCRIPT_JSDOC_TOKEN not set")


def test_javascript_jsdoc_round_trip():
    async def _run():
        a = JavascriptJsdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "javascript-jsdoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JAVASCRIPT_JSDOC_TOKEN"), reason="JAVASCRIPT_JSDOC_TOKEN not set")


def test_javascript_jsdoc_health():
    async def _run():
        a = JavascriptJsdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
