import pytest

pytest.importorskip("picard.adapters.prctl_name_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.prctl_name_adapter import PrctlNameAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = PrctlNameAdapter()
    ref = await a.write_chunk("hello-prctl")
    assert ref.adapter_name == "prctl-name"
    data = await a.read_chunk(ref)
    assert data == "hello-prctl"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_health_check():
    a = PrctlNameAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_list_and_close():
    a = PrctlNameAdapter()
    ref = await a.write_chunk("prctl-manifest-1-data")
    refs = await a.list_chunks("prctl-manifest-1")
    assert any(r.location == ref.location for r in refs)
    await a.close()
