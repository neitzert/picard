import asyncio, os
import pytest
from picard.adapters.gcs_bucket_label_adapter import GcsBucketLabelAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCS_BUCKET_LABEL_TOKEN"),
    reason="GCS_BUCKET_LABEL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GCS_BUCKET_LABEL_TOKEN"), reason="GCS_BUCKET_LABEL_TOKEN not set")


def test_gcs_bucket_label_round_trip():
    async def _run():
        a = GcsBucketLabelAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcs-bucket-label"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GCS_BUCKET_LABEL_TOKEN"), reason="GCS_BUCKET_LABEL_TOKEN not set")


def test_gcs_bucket_label_health():
    async def _run():
        a = GcsBucketLabelAdapter()
        assert await a.health_check()
    asyncio.run(_run())
