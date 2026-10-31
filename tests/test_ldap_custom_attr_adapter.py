"""Tests for LdapCustomAttrAdapter."""
import os
import pytest
from picard.adapters.ldap_custom_attr_adapter import LdapCustomAttrAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("LDAP_URL"),
    reason="LDAP_URL not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdC1jaHVuay1kYXRh"


@pytest.fixture
async def adapter():
    a = LdapCustomAttrAdapter(
        server_url=os.getenv("LDAP_URL", ""),
        bind_dn=os.getenv("LDAP_BIND_DN", ""),
        bind_password=os.getenv("LDAP_BIND_PASSWORD", ""),
        search_base=os.getenv("LDAP_BASE", "dc=example,dc=com"),
    )
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "ldap-custom-attr"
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
