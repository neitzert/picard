"""Tests for XMLRPCStructAdapter (stdlib only, no credentials, full round-trip)."""
import pytest


@pytest.fixture
async def adapter():
    from picard.adapters.xmlrpc_struct_adapter import XMLRPCStructAdapter
    a = XMLRPCStructAdapter()
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "xmlrpc-struct"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_xmlrpc:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert "xmlrpc-struct://" in ref.location
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:manifest_xmlrpc_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    with pytest.raises(Exception):
        await adapter.read_chunk(ref)


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_xmlrpc_list:1:1:1:dGVzdA=="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_xmlrpc_list")
    locations = [r.location for r in refs]
    assert ref.location in locations


@pytest.mark.asyncio
async def test_multiple_chunks(adapter):
    chunks = [f"PCHK:2:multi_xmlrpc:{i}:3:1:dGVzdA" for i in range(1, 4)]
    refs = [await adapter.write_chunk(c) for c in chunks]
    for ref, chunk in zip(refs, chunks):
        assert await adapter.read_chunk(ref) == chunk
