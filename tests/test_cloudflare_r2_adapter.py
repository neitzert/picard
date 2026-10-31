"""Tests for the Cloudflare R2 (S3-compatible) adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("CF_R2_ACCESS_KEY"), reason="CF_R2_ACCESS_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def test_import():
    pytest.importorskip("boto3")
    from picard.adapters.cloudflare_r2_adapter import CloudflareR2Adapter
    p = CloudflareR2Adapter(
        access_key_id="k",
        secret_access_key="s",
        account_id="a",
        bucket="b",
    ).profile()
    assert p.name == "cloudflare-r2"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.cloudflare_r2_adapter import CloudflareR2Adapter
    a = CloudflareR2Adapter(
        access_key=os.environ["CF_R2_ACCESS_KEY"],
        secret_key=os.environ.get("CF_R2_SECRET_KEY", ""),
        account_id=os.environ.get("CF_ACCOUNT_ID", ""),
        bucket=os.environ.get("CF_R2_BUCKET", ""),
    )
    enc = _enc("live")
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
