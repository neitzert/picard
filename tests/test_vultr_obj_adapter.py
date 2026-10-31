"""Tests for the Vultr Object Storage (S3-compatible) adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("VULTR_OBJ_ACCESS_KEY"), reason="VULTR_OBJ_ACCESS_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def test_import():
    pytest.importorskip("boto3")
    from picard.adapters.vultr_obj_adapter import VultrObjAdapter
    p = VultrObjAdapter(access_key="k", secret_key="s", bucket="b", hostname="ewr1.vultrobjects.com").profile()
    assert p.name == "vultr-obj"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.vultr_obj_adapter import VultrObjAdapter
    a = VultrObjAdapter(
        access_key=os.environ["VULTR_OBJ_ACCESS_KEY"],
        secret_key=os.environ.get("VULTR_OBJ_SECRET_KEY", ""),
        bucket=os.environ.get("VULTR_OBJ_BUCKET", ""),
        hostname=os.environ.get("VULTR_OBJ_HOSTNAME", "ewr1.vultrobjects.com"),
    )
    enc = _enc("live")
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
