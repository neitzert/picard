import pytest

pytest.importorskip("picard.adapters.posix_mqueue_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.posix_mqueue_adapter import PosixMqueueAdapter, _LIBRT_OK
from picard.adapters.base import StoredChunkRef


@pytest.mark.asyncio
async def test_write_read_delete():
    if not _LIBRT_OK:
        pytest.skip("librt not available")
    a = PosixMqueueAdapter()
    ref = await a.write_chunk("hello-mqueue")
    assert ref.adapter_name == "posix-mqueue"
    data = await a.read_chunk(ref)
    assert data == "hello-mqueue"
    ok = await a.delete_chunk(ref)
    assert ok


@pytest.mark.asyncio
async def test_health_check():
    a = PosixMqueueAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_list_chunks():
    if not _LIBRT_OK:
        pytest.skip("librt not available")
    a = PosixMqueueAdapter()
    ref = await a.write_chunk("mq-manifest-xyz-chunk")
    refs = await a.list_chunks("mq-manifest-xyz")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)
