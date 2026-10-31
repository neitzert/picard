"""Tests for BitcoinOrdinalsAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("BITCOIN_ORD_DATA_DIR"),
    reason="BITCOIN_ORD_DATA_DIR not set (requires ord CLI and funded signet wallet)",
)


@pytest.fixture
def adapter():
    from picard.adapters.bitcoin_ordinals_adapter import BitcoinOrdinalsAdapter
    return BitcoinOrdinalsAdapter(
        bitcoin_rpc_url=os.getenv("BITCOIN_RPC_URL", "http://127.0.0.1:38332"),
        ord_data_dir=os.getenv("BITCOIN_ORD_DATA_DIR", ""),
        network=os.getenv("BITCOIN_NETWORK", "signet"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "bitcoin-ordinals"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_ord:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("bitcoin-ordinals://")
    assert await adapter.delete_chunk(ref)
