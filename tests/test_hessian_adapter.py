"""Tests for HessianAdapter (stdlib, no credentials)."""
import pytest


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.hessian_adapter import HessianAdapter
    return HessianAdapter(storage_dir=str(tmp_path / "hessian"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "hessian"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_hessian:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".hessian")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    import pathlib
    chunk = "PCHK:2:manifest_hessian_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_hessian:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_hessian")
    assert ref.location in [r.location for r in refs]


@pytest.mark.asyncio
async def test_hessian_encoding(tmp_path):
    from picard.adapters.hessian_adapter import _encode_hessian, _decode_hessian
    raw = _encode_hessian("tok", "PCHK:2:m:1:1:1:dA", "m")
    tok, chunk, mid = _decode_hessian(raw)
    assert tok == "tok"
    assert chunk == "PCHK:2:m:1:1:1:dA"
    assert mid == "m"
