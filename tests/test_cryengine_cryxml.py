import asyncio, os
import pytest
from picard.adapters.cryengine_cryxml_adapter import CryengineCryxmlAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CRYENGINE_CRYXML_TOKEN"),
    reason="CRYENGINE_CRYXML_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CRYENGINE_CRYXML_TOKEN"), reason="CRYENGINE_CRYXML_TOKEN not set")


def test_cryengine_cryxml_round_trip():
    async def _run():
        a = CryengineCryxmlAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cryengine-cryxml"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CRYENGINE_CRYXML_TOKEN"), reason="CRYENGINE_CRYXML_TOKEN not set")


def test_cryengine_cryxml_health():
    async def _run():
        a = CryengineCryxmlAdapter()
        assert await a.health_check()
    asyncio.run(_run())
