"""Tests for minecraft_sign_adapter (credential-free, nbtlib required)."""

import pytest
import sys
import os
import tempfile

nbtlib = pytest.importorskip("nbtlib", reason="nbtlib not installed")

from picard.adapters.minecraft_sign_adapter import MinecraftSignAdapter


@pytest.fixture
def adapter(tmp_path):
    return MinecraftSignAdapter(storage_dir=str(tmp_path))


CHUNK = "PCHK:2:test-manifest-sign:0:1:1:dGVzdC1kYXRh"


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    ref1 = await adapter.write_chunk(CHUNK)
    ref2 = await adapter.write_chunk(CHUNK)
    refs = await adapter.list_chunks("test-manifest-sign")
    assert len(refs) >= 2


@pytest.mark.asyncio
async def test_delete(adapter):
    ref = await adapter.write_chunk(CHUNK)
    deleted = await adapter.delete_chunk(ref)
    assert deleted
    adapter._reg.clear()
    import json
    from pathlib import Path
    path = Path(json.loads(ref.location)["path"])
    assert not path.exists()


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True
