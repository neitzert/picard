import pytest

from picard.adapters.hpack_table_adapter import HpackTableAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = HpackTableAdapter()
    ref = await a.write_chunk("hello-hpack")
    assert ref.adapter_name == "hpack-table"
    data = await a.read_chunk(ref)
    assert data == "hello-hpack"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = HpackTableAdapter()
    ref = await a.write_chunk("hpack-manifest-001-data")
    refs = await a.list_chunks("hpack-manifest-001")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = HpackTableAdapter()
    assert await a.health_check() is True


@pytest.mark.asyncio
async def test_multiple_chunks_independent():
    a = HpackTableAdapter()
    r1 = await a.write_chunk("chunk-one")
    r2 = await a.write_chunk("chunk-two")
    assert await a.read_chunk(r1) == "chunk-one"
    assert await a.read_chunk(r2) == "chunk-two"
    await a.delete_chunk(r1)
    await a.delete_chunk(r2)
