import pytest

pytest.importorskip("picard.adapters.sysv_ipc_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.sysv_ipc_adapter import SysvIpcAdapter, _LIBC_OK


@pytest.mark.asyncio
async def test_write_read_delete():
    if not _LIBC_OK:
        pytest.skip("libc.so.6 not available")
    a = SysvIpcAdapter()
    ref = await a.write_chunk("hello-sysv")
    assert ref.adapter_name == "sysv-ipc"
    data = await a.read_chunk(ref)
    assert data == "hello-sysv"
    ok = await a.delete_chunk(ref)
    assert ok


@pytest.mark.asyncio
async def test_health_check():
    if not _LIBC_OK:
        pytest.skip("libc.so.6 not available")
    a = SysvIpcAdapter()
    assert await a.health_check() is True


@pytest.mark.asyncio
async def test_list_chunks():
    if not _LIBC_OK:
        pytest.skip("libc.so.6 not available")
    a = SysvIpcAdapter()
    ref = await a.write_chunk("sysv-manifest-abc-data")
    refs = await a.list_chunks("sysv-manifest-abc")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)
