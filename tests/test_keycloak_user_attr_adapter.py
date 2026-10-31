"""Tests for KeycloakUserAttrAdapter."""
import os
import pytest
from picard.adapters.keycloak_user_attr_adapter import KeycloakUserAttrAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("KEYCLOAK_URL"),
    reason="KEYCLOAK_URL not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdC1jaHVuay1kYXRh"


@pytest.fixture
async def adapter():
    a = KeycloakUserAttrAdapter(
        server_url=os.getenv("KEYCLOAK_URL", ""),
        realm=os.getenv("KEYCLOAK_REALM", "master"),
        admin_username=os.getenv("KEYCLOAK_ADMIN", "admin"),
        admin_password=os.getenv("KEYCLOAK_PASSWORD", ""),
    )
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "keycloak-user-attr"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    ref1 = await adapter.write_chunk(CHUNK)
    ref2 = await adapter.write_chunk(CHUNK)
    refs = await adapter.list_chunks("test-manifest")
    assert len(refs) >= 2
    await adapter.delete_chunk(ref1)
    await adapter.delete_chunk(ref2)


@pytest.mark.asyncio
async def test_delete(adapter):
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.delete_chunk(ref)
    assert result
