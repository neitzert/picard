"""Tests for JSONRPCIdAdapter (requires aiohttp, no credentials, full round-trip)."""
import pytest

aiohttp = pytest.importorskip("aiohttp", reason="aiohttp not installed")
httpx = pytest.importorskip("httpx", reason="httpx not installed")


@pytest.fixture
async def adapter():
    from picard.adapters.jsonrpc_id_adapter import JSONRPCIdAdapter
    a = JSONRPCIdAdapter()
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "jsonrpc-id-field"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_jsonrpc:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert "jsonrpc-id-field://" in ref.location
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:manifest_jrpc_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_jsonrpc_list:1:1:1:dGVzdA=="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_jsonrpc_list")
    locations = [r.location for r in refs]
    assert ref.location in locations


@pytest.mark.asyncio
async def test_multiple_chunks(adapter):
    chunks = [f"PCHK:2:multi_jrpc:{i}:3:1:dGVzdA" for i in range(1, 4)]
    refs = [await adapter.write_chunk(c) for c in chunks]
    for ref, chunk in zip(refs, chunks):
        assert await adapter.read_chunk(ref) == chunk
