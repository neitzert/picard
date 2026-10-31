"""Tests for MsgpackExtAdapter (requires msgpack, no credentials)."""
import pytest

msgpack = pytest.importorskip("msgpack", reason="msgpack not installed")


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.msgpack_ext_adapter import MsgpackExtAdapter
    return MsgpackExtAdapter(storage_dir=str(tmp_path / "msgpack"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "msgpack-ext"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_mp:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".msgpack")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    import pathlib
    chunk = "PCHK:2:manifest_mp_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_mp:1:1:1:dGVzdA=="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_mp")
    locations = [r.location for r in refs]
    assert ref.location in locations


@pytest.mark.asyncio
async def test_ext_type_preserved(tmp_path):
    from picard.adapters.msgpack_ext_adapter import MsgpackExtAdapter, _EXT_TYPE
    import msgpack
    import pathlib
    adapter = MsgpackExtAdapter(storage_dir=str(tmp_path / "mp2"))
    chunk = "PCHK:2:ext_type_check:1:1:1:dA=="
    ref = await adapter.write_chunk(chunk)
    data = pathlib.Path(ref.location).read_bytes()
    value = msgpack.unpackb(data)
    assert isinstance(value, msgpack.ExtType)
    assert value.code == _EXT_TYPE
