"""Tests for the Backblaze B2 (S3-compatible) adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("B2_ACCESS_KEY"), reason="B2_ACCESS_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def test_import():
    pytest.importorskip("boto3")
    from picard.adapters.backblaze_b2_adapter import BackblazeB2Adapter
    p = BackblazeB2Adapter(access_key="k", secret_key="s", bucket="b", endpoint_url="https://s3.us-west-001.backblazeb2.com").profile()
    assert p.name == "backblaze-b2"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.backblaze_b2_adapter import BackblazeB2Adapter
    a = BackblazeB2Adapter(
        access_key=os.environ["B2_ACCESS_KEY"],
        secret_key=os.environ.get("B2_SECRET_KEY", ""),
        bucket=os.environ.get("B2_BUCKET", ""),
        endpoint_url=os.environ.get("B2_ENDPOINT_URL", ""),
    )
    enc = _enc("live")
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
