"""Tests for the iDrive E2 (S3-compatible) adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("IDRIVE_E2_ACCESS_KEY"), reason="IDRIVE_E2_ACCESS_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def test_import():
    pytest.importorskip("boto3")
    from picard.adapters.idrive_e2_adapter import IDriveE2Adapter
    p = IDriveE2Adapter(access_key="k", secret_key="s", bucket="b", endpoint_url="https://x.e2.idrivee2-1.com").profile()
    assert p.name == "idrive-e2"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.idrive_e2_adapter import IDriveE2Adapter
    a = IDriveE2Adapter(
        access_key=os.environ["IDRIVE_E2_ACCESS_KEY"],
        secret_key=os.environ.get("IDRIVE_E2_SECRET_KEY", ""),
        bucket=os.environ.get("IDRIVE_E2_BUCKET", ""),
        endpoint_url=os.environ.get("IDRIVE_E2_ENDPOINT_URL", ""),
    )
    enc = _enc("live")
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
