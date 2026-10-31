"""Tests for ProtobufUnknownFieldAdapter (stdlib only, no credentials)."""
import pytest
import tempfile
import pathlib


@pytest.fixture
def adapter(tmp_path):
    from picard.adapters.protobuf_unknown_field_adapter import ProtobufUnknownFieldAdapter
    return ProtobufUnknownFieldAdapter(storage_dir=str(tmp_path / "proto"))


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "protobuf-unknown-field"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:manifest_proto:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.endswith(".pb")
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:manifest_proto_del:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert await adapter.delete_chunk(ref)
    assert not pathlib.Path(ref.location).exists()


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:test_list_pb:1:1:1:dGVzdA=="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("test_list_pb")
    locations = [r.location for r in refs]
    assert ref.location in locations


@pytest.mark.asyncio
async def test_varint_encoding():
    from picard.adapters.protobuf_unknown_field_adapter import _encode_varint, _decode_varint
    for n in [0, 1, 127, 128, 255, 300, 16383, 16384, 2097151]:
        encoded = _encode_varint(n)
        decoded, pos = _decode_varint(encoded, 0)
        assert decoded == n, f"varint roundtrip failed for {n}"


@pytest.mark.asyncio
async def test_field_encoding():
    from picard.adapters.protobuf_unknown_field_adapter import _encode_field, _decode_field
    payload = b"hello picard"
    encoded = _encode_field(9999, 2, payload)
    field_num, wire_type, decoded_payload = _decode_field(encoded)
    assert field_num == 9999
    assert wire_type == 2
    assert decoded_payload == payload
