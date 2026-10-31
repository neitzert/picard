"""Tests for keyboard-led adapter (Linux only)."""

import sys
import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "linux",
    reason="requires Linux",
)

CHUNK = "PCHK:2:manifest1:0:0:1:dGVzdGNodW5r"


@pytest.fixture
def adapter():
    from picard.adapters.keyboard_led_adapter import KeyboardLedAdapter
    return KeyboardLedAdapter()


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "keyboard-led"
    assert p.max_chunk_bytes > 0


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "keyboard-led"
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
