import asyncio, os
import pytest
from picard.adapters.fsharp_xmldoc_adapter import FsharpXmldocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FSHARP_XMLDOC_TOKEN"),
    reason="FSHARP_XMLDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FSHARP_XMLDOC_TOKEN"), reason="FSHARP_XMLDOC_TOKEN not set")


def test_fsharp_xmldoc_round_trip():
    async def _run():
        a = FsharpXmldocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fsharp-xmldoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FSHARP_XMLDOC_TOKEN"), reason="FSHARP_XMLDOC_TOKEN not set")


def test_fsharp_xmldoc_health():
    async def _run():
        a = FsharpXmldocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
