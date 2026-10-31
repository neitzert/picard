"""Tests for ThriftBinaryAdapter (stdlib only, no credentials)."""
import pytest


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.thrift_binary_adapter import ThriftBinaryAdapter
    return ThriftBinaryAdapter(storage_dir=str(tmp_path / "thrift"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "thrift-binary"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_thrift:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".thrift.bin")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    import pathlib
    chunk = "PCHK:2:manifest_thrift_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_thrift:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_thrift")
    assert ref.location in [r.location for r in refs]


@pytest.mark.asyncio
async def test_binary_encoding(tmp_path):
    """Verify the TBinaryProtocol encoding round-trips correctly."""
    from picard.adapters.thrift_binary_adapter import _encode_thrift, _decode_fields
    raw = _encode_thrift("tok", "PCHK:2:m:1:1:1:dA", "m")
    tok, chunk, mid = _decode_fields(raw)
    assert tok == "tok"
    assert chunk == "PCHK:2:m:1:1:1:dA"
    assert mid == "m"
