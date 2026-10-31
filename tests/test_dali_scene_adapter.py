"""Tests for dali-scene adapter."""

import pytest

CHUNK = "PCHK:2:manifest1:0:0:1:dGVzdGNodW5r"


@pytest.fixture
def adapter():
    from picard.adapters.dali_scene_adapter import DaliSceneAdapter
    return DaliSceneAdapter(interface="dummy")


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    result = await adapter.health_check()
    if not result:
        pytest.skip("python-dali not installed")
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "dali-scene"
    out = await adapter.read_chunk(ref)
    assert out == CHUNK


@pytest.mark.asyncio
async def test_delete(adapter):
    if not await adapter.health_check():
        pytest.skip("python-dali not installed")
    ref = await adapter.write_chunk(CHUNK)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True
    with pytest.raises((KeyError, Exception)):
        await adapter.read_chunk(ref)


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    if not await adapter.health_check():
        pytest.skip("python-dali not installed")
    import uuid
    mid = uuid.uuid4().hex
    chunk = f"PCHK:2:{mid}:0:0:2:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks(mid)
    assert any(r.location == ref.location for r in refs)
