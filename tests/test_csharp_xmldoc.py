import asyncio, os
import pytest
from picard.adapters.csharp_xmldoc_adapter import CsharpXmldocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CSHARP_XMLDOC_TOKEN"),
    reason="CSHARP_XMLDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CSHARP_XMLDOC_TOKEN"), reason="CSHARP_XMLDOC_TOKEN not set")


def test_csharp_xmldoc_round_trip():
    async def _run():
        a = CsharpXmldocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "csharp-xmldoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CSHARP_XMLDOC_TOKEN"), reason="CSHARP_XMLDOC_TOKEN not set")


def test_csharp_xmldoc_health():
    async def _run():
        a = CsharpXmldocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
