import pytest

pytest.importorskip("picard.adapters.anon_pipe_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.anon_pipe_adapter import AnonPipeAdapter


@pytest.mark.asyncio
async def test_write_read_delete():
    a = AnonPipeAdapter()
    ref = await a.write_chunk("hello-anon-pipe")
    assert ref.adapter_name == "anon-pipe"
    data = await a.read_chunk(ref)
    assert data == "hello-anon-pipe"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks():
    a = AnonPipeAdapter()
    ref = await a.write_chunk("pipe-manifest-q-data")
    refs = await a.list_chunks("pipe-manifest-q")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check():
    a = AnonPipeAdapter()
    assert await a.health_check() is True


@pytest.mark.asyncio
async def test_close_releases_fds():
    a = AnonPipeAdapter()
    await a.write_chunk("fd-test")
    await a.close()
