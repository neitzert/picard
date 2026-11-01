import asyncio, os
import pytest
from picard.adapters.nestjs_description_adapter import NestjsDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NESTJS_TOKEN"),
    reason="NESTJS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NESTJS_TOKEN"), reason="NESTJS_TOKEN not set")


def test_nestjs_description_round_trip():
    async def _run():
        a = NestjsDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nestjs-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NESTJS_TOKEN"), reason="NESTJS_TOKEN not set")


def test_nestjs_description_health():
    async def _run():
        a = NestjsDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
