"""Tests for AvroSchemaRegistryAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("SCHEMA_REGISTRY_URL"),
    reason="SCHEMA_REGISTRY_URL not set (requires Confluent Schema Registry)",
)


@pytest.fixture
def adapter():
    from picard.adapters.avro_schema_registry_adapter import AvroSchemaRegistryAdapter
    return AvroSchemaRegistryAdapter(
        schema_registry_url=os.getenv("SCHEMA_REGISTRY_URL", "http://localhost:8081"),
        api_key=os.getenv("SCHEMA_REGISTRY_API_KEY", ""),
        api_secret=os.getenv("SCHEMA_REGISTRY_API_SECRET", ""),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "avro-schema-registry"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_avro:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("avro-schema-registry://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
