"""Tests for the Wasabi S3-compatible adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("WASABI_ACCESS_KEY"), reason="WASABI_ACCESS_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def test_import():
    pytest.importorskip("boto3")
    from picard.adapters.wasabi_s3_adapter import WasabiS3Adapter
    p = WasabiS3Adapter(access_key_id="k", secret_access_key="s", bucket="b").profile()
    assert p.name == "wasabi-s3"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.wasabi_s3_adapter import WasabiS3Adapter
    a = WasabiS3Adapter(
        access_key_id=os.environ["WASABI_ACCESS_KEY"],
        secret_access_key=os.environ.get("WASABI_SECRET_KEY", ""),
        bucket=os.environ.get("WASABI_BUCKET", ""),
        region=os.environ.get("WASABI_REGION", "us-east-1"),
    )
    enc = _enc("live")
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
