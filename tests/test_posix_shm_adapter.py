import sys
import pytest

pytest.importorskip("picard.adapters.posix_shm_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.posix_shm_adapter import PosixShmAdapter


@pytest.mark.asyncio
async def test_write_read_delete(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.posix_shm_adapter._SHM_DIR", str(tmp_path))
    a = PosixShmAdapter()
    ref = await a.write_chunk("hello-posix-shm")
    assert ref.adapter_name == "posix-shm"
    data = await a.read_chunk(ref)
    assert data == "hello-posix-shm"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.posix_shm_adapter._SHM_DIR", str(tmp_path))
    a = PosixShmAdapter()
    ref = await a.write_chunk("shm-manifest-abc-data")
    refs = await a.list_chunks("shm-manifest-abc")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.posix_shm_adapter._SHM_DIR", str(tmp_path))
    a = PosixShmAdapter()
    assert await a.health_check() is True
