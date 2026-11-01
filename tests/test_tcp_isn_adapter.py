import pytest

pytest.importorskip("picard.adapters.tcp_isn_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.tcp_isn_adapter import TcpIsnAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = TcpIsnAdapter()
    ref = await a.write_chunk("hello-tcp-isn")
    assert ref.adapter_name == "tcp-isn"
    import json
    loc = json.loads(ref.location)
    assert "isn" in loc
    assert loc["isn"] > 0
    data = await a.read_chunk(ref)
    assert data == "hello-tcp-isn"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_deterministic_isn():
    a = TcpIsnAdapter()
    from picard.adapters.tcp_isn_adapter import _chunk_to_isn
    isn1 = _chunk_to_isn("same-chunk")
    isn2 = _chunk_to_isn("same-chunk")
    assert isn1 == isn2
    isn3 = _chunk_to_isn("different-chunk")
    assert isn1 != isn3


@pytest.mark.asyncio
async def test_list_chunks():
    a = TcpIsnAdapter()
    ref = await a.write_chunk("tcp-manifest-1-data")
    refs = await a.list_chunks("tcp-manifest-1")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = TcpIsnAdapter()
    assert await a.health_check() is True
