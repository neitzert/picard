import asyncio, os
import pytest
from picard.adapters.s3_object_metadata_adapter import S3ObjectMetadataAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("S3_OBJECT_METADATA_TOKEN"),
    reason="S3_OBJECT_METADATA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("S3_OBJECT_METADATA_TOKEN"), reason="S3_OBJECT_METADATA_TOKEN not set")


def test_s3_object_metadata_round_trip():
    async def _run():
        a = S3ObjectMetadataAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "s3-object-metadata"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("S3_OBJECT_METADATA_TOKEN"), reason="S3_OBJECT_METADATA_TOKEN not set")


def test_s3_object_metadata_health():
    async def _run():
        a = S3ObjectMetadataAdapter()
        assert await a.health_check()
    asyncio.run(_run())
