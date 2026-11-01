import pytest
import os

pytest.importorskip("picard.adapters.cgroup_limits_adapter", reason="requires Linux", exc_type=ImportError)

from picard.adapters.cgroup_limits_adapter import CgroupLimitsAdapter


@pytest.mark.asyncio
async def test_write_read_delete(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.cgroup_limits_adapter._CG_DIR", str(tmp_path))
    monkeypatch.setattr("picard.adapters.cgroup_limits_adapter._CG_ROOT", str(tmp_path))
    a = CgroupLimitsAdapter()
    ref = await a.write_chunk("hello-cgroup")
    assert ref.adapter_name == "cgroup-limits"
    data = await a.read_chunk(ref)
    assert data == "hello-cgroup"
    ok = await a.delete_chunk(ref)
    assert ok
    assert await a.read_chunk(ref) == ""


@pytest.mark.asyncio
async def test_list_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.cgroup_limits_adapter._CG_DIR", str(tmp_path))
    monkeypatch.setattr("picard.adapters.cgroup_limits_adapter._CG_ROOT", str(tmp_path))
    a = CgroupLimitsAdapter()
    ref = await a.write_chunk("cgroup-manifest-1-data")
    refs = await a.list_chunks("cgroup-manifest-1")
    assert any(r.location == ref.location for r in refs)
    await a.delete_chunk(ref)


@pytest.mark.asyncio
async def test_health_check(tmp_path, monkeypatch):
    monkeypatch.setattr("picard.adapters.cgroup_limits_adapter._CG_ROOT", str(tmp_path))
    a = CgroupLimitsAdapter()
    assert await a.health_check() is True
