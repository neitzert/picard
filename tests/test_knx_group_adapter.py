"""Tests for knx-group adapter."""

import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("KNX_TEST_HOST"),
    reason="KNX_TEST_HOST not set",
)

CHUNK = "PCHK:2:manifest1:0:0:1:dGVzdGNodW5r"


@pytest.fixture
def adapter():
    from picard.adapters.knx_group_adapter import KnxGroupAdapter
    return KnxGroupAdapter(host=os.getenv("KNX_TEST_HOST", "localhost"))


@pytest.mark.asyncio
async def test_health_check(adapter):
    result = await adapter.health_check()
    assert isinstance(result, bool)


@pytest.mark.asyncio
async def test_roundtrip_in_process(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "knx-group"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_delete(adapter):
    ref = await adapter.write_chunk(CHUNK)
    deleted = await adapter.delete_chunk(ref)
    assert deleted is True


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    import uuid
    mid = uuid.uuid4().hex
    chunk = f"PCHK:2:{mid}:0:0:2:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    refs = await adapter.list_chunks(mid)
    assert any(r.location == ref.location for r in refs)
