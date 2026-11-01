import pytest

pytest.importorskip("picard.adapters.abstract_socket_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.abstract_socket_adapter import AbstractSocketAdapter
from picard.adapters.base import StoredChunkRef


@pytest.mark.asyncio
async def test_write_read_delete():
    a = AbstractSocketAdapter()
    ref = await a.write_chunk("hello-abstract-socket")
    assert ref.adapter_name == "abstract-socket"
    data = await a.read_chunk(ref)
    assert data == "hello-abstract-socket"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = AbstractSocketAdapter()
    ref = await a.write_chunk("manifest-abc-chunk1")
    refs = await a.list_chunks("manifest-abc")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = AbstractSocketAdapter()
    assert await a.health_check() is True


@pytest.mark.asyncio
async def test_close():
    a = AbstractSocketAdapter()
    ref = await a.write_chunk("close-me")
    await a.close()
    assert await a.read_chunk(ref) == ""
