"""Tests for SuiObjectAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("SUI_PRIVATE_KEY") or not os.getenv("SUI_STORE_OBJECT_ID"),
    reason="SUI_PRIVATE_KEY and SUI_STORE_OBJECT_ID not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.sui_object_adapter import SuiObjectAdapter
    return SuiObjectAdapter(
        private_key=os.getenv("SUI_PRIVATE_KEY", ""),
        store_object_id=os.getenv("SUI_STORE_OBJECT_ID", ""),
        package_id=os.getenv("SUI_PACKAGE_ID", ""),
        network="testnet",
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "sui-object"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_sui:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("sui-object://")
    assert await adapter.delete_chunk(ref)
