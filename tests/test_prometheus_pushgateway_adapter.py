"""Tests for prometheus-pushgateway adapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("PUSHGATEWAY_URL"), reason="PUSHGATEWAY_URL not set"
)


@pytest.fixture
def adapter():
    from picard.adapters.prometheus_pushgateway_adapter import PrometheusPushgatewayAdapter
    return PrometheusPushgatewayAdapter(pushgateway_url=os.environ["PUSHGATEWAY_URL"])


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    chunk = "PCHK:2:test-manifest:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    result = await adapter.read_chunk(ref)
    assert result == chunk


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    chunk = "PCHK:2:list-manifest-pushgw:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks("list-manifest-pushgw")
    assert any(r.location == ref.location for r in refs)


@pytest.mark.asyncio
async def test_delete(adapter):
    chunk = "PCHK:2:del-manifest-pushgw:0:0:1:aGVsbG8="
    ref = await adapter.write_chunk(chunk)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert result is True
