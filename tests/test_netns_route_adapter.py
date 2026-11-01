import pytest

pytest.importorskip("picard.adapters.netns_route_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.netns_route_adapter import NetnsRouteAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = NetnsRouteAdapter()
    ref = await a.write_chunk("hello-netns")
    assert ref.adapter_name == "netns-route"
    data = await a.read_chunk(ref)
    assert data == "hello-netns"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = NetnsRouteAdapter()
    ref = await a.write_chunk("netns-manifest-a-data")
    refs = await a.list_chunks("netns-manifest-a")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = NetnsRouteAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)
