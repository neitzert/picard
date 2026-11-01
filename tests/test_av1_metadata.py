import asyncio, os
import pytest
from picard.adapters.av1_metadata_adapter import Av1MetadataAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AV1_METADATA_API_TOKEN"),
    reason="AV1_METADATA_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AV1_METADATA_API_TOKEN"), reason="AV1_METADATA_API_TOKEN not set")


def test_av1_metadata_round_trip():
    async def _run():
        a = Av1MetadataAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "av1-metadata"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AV1_METADATA_API_TOKEN"), reason="AV1_METADATA_API_TOKEN not set")


def test_av1_metadata_health():
    async def _run():
        a = Av1MetadataAdapter()
        assert await a.health_check()
    asyncio.run(_run())
