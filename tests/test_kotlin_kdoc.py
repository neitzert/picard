import asyncio, os
import pytest
from picard.adapters.kotlin_kdoc_adapter import KotlinKdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KOTLIN_KDOC_TOKEN"),
    reason="KOTLIN_KDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KOTLIN_KDOC_TOKEN"), reason="KOTLIN_KDOC_TOKEN not set")


def test_kotlin_kdoc_round_trip():
    async def _run():
        a = KotlinKdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kotlin-kdoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KOTLIN_KDOC_TOKEN"), reason="KOTLIN_KDOC_TOKEN not set")


def test_kotlin_kdoc_health():
    async def _run():
        a = KotlinKdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
