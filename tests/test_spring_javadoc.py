import asyncio, os
import pytest
from picard.adapters.spring_javadoc_adapter import SpringJavadocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPRING_JAVADOC_TOKEN"),
    reason="SPRING_JAVADOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SPRING_JAVADOC_TOKEN"), reason="SPRING_JAVADOC_TOKEN not set")


def test_spring_javadoc_round_trip():
    async def _run():
        a = SpringJavadocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "spring-javadoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SPRING_JAVADOC_TOKEN"), reason="SPRING_JAVADOC_TOKEN not set")


def test_spring_javadoc_health():
    async def _run():
        a = SpringJavadocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
