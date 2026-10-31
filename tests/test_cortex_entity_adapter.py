"""Tests for cortex-entity adapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("CORTEX_API_TOKEN"), reason="CORTEX_API_TOKEN not set"
)


@pytest.fixture
def adapter():
    from picard.adapters.cortex_entity_adapter import CortexEntityAdapter
    return CortexEntityAdapter(
        api_token=os.environ["CORTEX_API_TOKEN"],
        cortex_url=os.getenv("CORTEX_URL", "https://api.cortex.io"),
    )


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:test-manifest:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:list-manifest-cortex:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("list-manifest-cortex")
    assert any(r.location == ref.location for r in refs)


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:del-manifest-cortex:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True
