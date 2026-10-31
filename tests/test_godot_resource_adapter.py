"""Tests for godot_resource_adapter (credential-free, pure file I/O)."""

import pytest
from pathlib import Path

from picard.adapters.godot_resource_adapter import GodotResourceAdapter


@pytest.fixture
def adapter(tmp_path):
    return GodotResourceAdapter(storage_dir=str(tmp_path))


CHUNK = "PCHK:2:test-manifest-godot:0:1:1:dGVzdC1kYXRh"


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    await adapter.write_chunk(CHUNK)
    await adapter.write_chunk(CHUNK)
    refs = await adapter.list_chunks("test-manifest-godot")
    assert len(refs) >= 2


@pytest.mark.asyncio
async def test_delete(adapter):
    ref = await adapter.write_chunk(CHUNK)
    import json
    path = Path(json.loads(ref.location)["path"])
    assert path.exists()
    deleted = await adapter.delete_chunk(ref)
    assert deleted
    assert not path.exists()


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True


@pytest.mark.asyncio
async def test_persists_across_instances(tmp_path):
    a1 = GodotResourceAdapter(storage_dir=str(tmp_path))
    ref = await a1.write_chunk(CHUNK)
    await a1.close()

    a2 = GodotResourceAdapter(storage_dir=str(tmp_path))
    result = await a2.read_chunk(ref)
    assert result == CHUNK
