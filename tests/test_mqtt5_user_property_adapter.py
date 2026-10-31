"""Tests for MQTT5UserPropertyAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("MQTT5_HOST"),
    reason="MQTT5_HOST not set (requires MQTT 5.0 broker)",
)


@pytest.fixture
def adapter():
    from picard.adapters.mqtt5_user_property_adapter import MQTT5UserPropertyAdapter
    return MQTT5UserPropertyAdapter(
        host=os.getenv("MQTT5_HOST", "localhost"),
        port=int(os.getenv("MQTT5_PORT", "1883")),
        username=os.getenv("MQTT5_USERNAME", ""),
        password=os.getenv("MQTT5_PASSWORD", ""),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "mqtt5-user-property"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_mqtt5_up:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("mqtt5-user-property://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
