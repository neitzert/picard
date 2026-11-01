import pytest

pytest.importorskip("picard.adapters.process_title_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.process_title_adapter import ProcessTitleAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = ProcessTitleAdapter()
    ref = await a.write_chunk("hello-proctitle")
    assert ref.adapter_name == "process-title"
    data = await a.read_chunk(ref)
    assert data == "hello-proctitle"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = ProcessTitleAdapter()
    ref = await a.write_chunk("proctitle-manifest-1-data")
    refs = await a.list_chunks("proctitle-manifest-1")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = ProcessTitleAdapter()
    result = await a.health_check()
    assert isinstance(result, bool)
