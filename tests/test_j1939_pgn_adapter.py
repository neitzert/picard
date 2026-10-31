"""Tests for j1939-pgn adapter (Linux + vcan0 required)."""

import os
import sys
import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or not os.path.exists("/sys/class/net/vcan0"),
    reason="requires Linux with vcan0",
)

CHUNK = "PCHK:2:manifest1:0:0:1:dGVzdGNodW5r"


@pytest.fixture
def adapter():
    from picard.adapters.j1939_pgn_adapter import J1939PgnAdapter
    return J1939PgnAdapter(channel="vcan0")


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True


@pytest.mark.asyncio
async def test_roundtrip_in_process(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "j1939-pgn"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_delete(adapter):
    ref = await adapter.write_chunk(CHUNK)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True
    with pytest.raises((KeyError, Exception)):
        await adapter.read_chunk(ref)


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    import uuid
    mid = uuid.uuid4().hex
    chunk = f"PCHK:2:{mid}:0:0:2:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks(mid)
    assert any(r.location == ref.location for r in refs)
