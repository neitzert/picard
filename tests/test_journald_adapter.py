import pytest

pytest.importorskip("picard.adapters.journald_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.journald_adapter import JournaldAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = JournaldAdapter()
    ref = await a.write_chunk("hello-journald")
    assert ref.adapter_name == "journald"
    data = await a.read_chunk(ref)
    assert data == "hello-journald"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = JournaldAdapter()
    ref = await a.write_chunk("journald-manifest-xyz-data")
    refs = await a.list_chunks("journald-manifest-xyz")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = JournaldAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)
