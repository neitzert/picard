"""Tests for AptosTableAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("APTOS_PRIVATE_KEY") or not os.getenv("APTOS_CONTRACT_ADDRESS"),
    reason="APTOS_PRIVATE_KEY and APTOS_CONTRACT_ADDRESS not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.aptos_table_adapter import AptosTableAdapter
    return AptosTableAdapter(
        private_key=os.getenv("APTOS_PRIVATE_KEY", ""),
        contract_address=os.getenv("APTOS_CONTRACT_ADDRESS", ""),
        network=os.getenv("APTOS_NETWORK", "devnet"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "aptos-table"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_aptos:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("aptos-table://")
    assert await adapter.delete_chunk(ref)
