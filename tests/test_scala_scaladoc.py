import asyncio, os
import pytest
from picard.adapters.scala_scaladoc_adapter import ScalaScaladocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SCALA_SCALADOC_TOKEN"),
    reason="SCALA_SCALADOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SCALA_SCALADOC_TOKEN"), reason="SCALA_SCALADOC_TOKEN not set")


def test_scala_scaladoc_round_trip():
    async def _run():
        a = ScalaScaladocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "scala-scaladoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SCALA_SCALADOC_TOKEN"), reason="SCALA_SCALADOC_TOKEN not set")


def test_scala_scaladoc_health():
    async def _run():
        a = ScalaScaladocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
