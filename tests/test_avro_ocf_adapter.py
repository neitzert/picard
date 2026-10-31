"""Tests for AvroOCFAdapter (requires fastavro)."""
import pytest

fastavro = pytest.importorskip("fastavro", reason="fastavro not installed")


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.avro_ocf_adapter import AvroOCFAdapter
    return AvroOCFAdapter(storage_dir=str(tmp_path / "avro"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "avro-ocf"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_avro:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".avro")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    import pathlib
    chunk = "PCHK:2:manifest_avro_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_avro:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_avro")
    assert ref.location in [r.location for r in refs]
