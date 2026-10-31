"""Tests for SmileFormatAdapter (stdlib, no credentials)."""
import pytest


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.smile_format_adapter import SmileFormatAdapter
    return SmileFormatAdapter(storage_dir=str(tmp_path / "smile"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "smile-format"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_smile:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".smile")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    import pathlib
    chunk = "PCHK:2:manifest_smile_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_smile:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_smile")
    assert ref.location in [r.location for r in refs]


@pytest.mark.asyncio
async def test_smile_header(tmp_path):
    from picard.adapters.smile_format_adapter import SmileFormatAdapter, _SMILE_HEADER
    a = SmileFormatAdapter(storage_dir=str(tmp_path / "smile2"))
    chunk = "PCHK:2:hdr:1:1:1:dA"
    ref = await a.write_chunk(chunk)
    import pathlib
    raw = pathlib.Path(ref.location).read_bytes()
    assert raw[:4] == _SMILE_HEADER
