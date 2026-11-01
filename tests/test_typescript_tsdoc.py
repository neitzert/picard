import asyncio, os
import pytest
from picard.adapters.typescript_tsdoc_adapter import TypescriptTsdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TYPESCRIPT_TSDOC_TOKEN"),
    reason="TYPESCRIPT_TSDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TYPESCRIPT_TSDOC_TOKEN"), reason="TYPESCRIPT_TSDOC_TOKEN not set")


def test_typescript_tsdoc_round_trip():
    async def _run():
        a = TypescriptTsdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "typescript-tsdoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TYPESCRIPT_TSDOC_TOKEN"), reason="TYPESCRIPT_TSDOC_TOKEN not set")


def test_typescript_tsdoc_health():
    async def _run():
        a = TypescriptTsdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
