"""Tests for MQTT5CorrelationDataAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("MQTT5_HOST"),
    reason="MQTT5_HOST not set (requires MQTT 5.0 broker)",
)


@pytest.fixture
def adapter():
    from picard.adapters.mqtt5_correlation_data_adapter import MQTT5CorrelationDataAdapter
    return MQTT5CorrelationDataAdapter(
        host=os.getenv("MQTT5_HOST", "localhost"),
        port=int(os.getenv("MQTT5_PORT", "1883")),
        username=os.getenv("MQTT5_USERNAME", ""),
        password=os.getenv("MQTT5_PASSWORD", ""),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "mqtt5-correlation-data"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_mqtt5_cd:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("mqtt5-correlation-data://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
