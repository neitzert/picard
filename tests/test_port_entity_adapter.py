"""Tests for port-entity adapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("PORT_CLIENT_ID"), reason="PORT_CLIENT_ID not set"
)


@pytest.fixture
def adapter():
    from picard.adapters.port_entity_adapter import PortEntityAdapter
    return PortEntityAdapter(
        client_id=os.environ["PORT_CLIENT_ID"],
        client_secret=os.environ.get("PORT_CLIENT_SECRET", ""),
        blueprint_id=os.getenv("PORT_BLUEPRINT_ID", "picard_chunk"),
    )


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:test-manifest:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:list-manifest-port:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("list-manifest-port")
    assert any(r.location == ref.location for r in refs)


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:del-manifest-port:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True
