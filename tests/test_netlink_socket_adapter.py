import pytest

pytest.importorskip("picard.adapters.netlink_socket_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.netlink_socket_adapter import NetlinkSocketAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = NetlinkSocketAdapter()
    try:
        ref = await a.write_chunk("hello-netlink")
    except RuntimeError as exc:
        pytest.skip(f"netlink socket unavailable: {exc}")
    assert ref.adapter_name == "netlink-socket"
    data = await a.read_chunk(ref)
    assert data == "hello-netlink"
    ok = await a.delete_chunk(ref)
    assert ok


@pytest.mark.asyncio
async def test_list_chunks():
    a = NetlinkSocketAdapter()
    try:
        ref = await a.write_chunk("netlink-manifest-y-data")
    except RuntimeError:
        pytest.skip("netlink socket unavailable")
    refs = await a.list_chunks("netlink-manifest-y")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = NetlinkSocketAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)
