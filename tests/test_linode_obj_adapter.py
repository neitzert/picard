"""Tests for the Linode Object Storage (S3-compatible) adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("LINODE_OBJ_ACCESS_KEY"), reason="LINODE_OBJ_ACCESS_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def test_import():
    pytest.importorskip("boto3")
    from picard.adapters.linode_obj_adapter import LinodeObjAdapter
    p = LinodeObjAdapter(access_key="k", secret_key="s", bucket="b", cluster="us-east-1").profile()
    assert p.name == "linode-obj"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.linode_obj_adapter import LinodeObjAdapter
    a = LinodeObjAdapter(
        access_key=os.environ["LINODE_OBJ_ACCESS_KEY"],
        secret_key=os.environ.get("LINODE_OBJ_SECRET_KEY", ""),
        bucket=os.environ.get("LINODE_OBJ_BUCKET", ""),
        cluster=os.environ.get("LINODE_OBJ_CLUSTER", "us-east-1"),
    )
    enc = _enc("live")
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
