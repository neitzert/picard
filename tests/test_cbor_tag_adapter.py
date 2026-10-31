"""Tests for CBORTagAdapter (requires cbor2, no credentials)."""
import pytest

cbor2 = pytest.importorskip("cbor2", reason="cbor2 not installed")


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.cbor_tag_adapter import CBORTagAdapter
    return CBORTagAdapter(storage_dir=str(tmp_path / "cbor"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "cbor-tag"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_cbor:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".cbor")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    import pathlib
    chunk = "PCHK:2:manifest_cbor_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_cbor:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_cbor")
    locations = [r.location for r in refs]
    assert ref.location in locations


@pytest.mark.asyncio
async def test_cbor_tag_number_preserved(tmp_path):
    from picard.adapters.cbor_tag_adapter import CBORTagAdapter, _TAG_NUMBER
    import cbor2
    adapter = CBORTagAdapter(storage_dir=str(tmp_path / "cbor2"))
    chunk = "PCHK:2:tag_check:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    import pathlib
    data = pathlib.Path(ref.location).read_bytes()
    tagged = cbor2.loads(data)
    assert isinstance(tagged, cbor2.CBORTag)
    assert tagged.tag == _TAG_NUMBER
