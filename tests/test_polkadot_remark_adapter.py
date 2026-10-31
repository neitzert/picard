"""Tests for PolkadotRemarkAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("POLKADOT_MNEMONIC"),
    reason="POLKADOT_MNEMONIC not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.polkadot_remark_adapter import PolkadotRemarkAdapter
    return PolkadotRemarkAdapter(
        ws_url=os.getenv("POLKADOT_WS_URL", "wss://westend-rpc.polkadot.io"),
        mnemonic_or_seed=os.getenv("POLKADOT_MNEMONIC", ""),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "polkadot-remark"
    assert p.max_chunk_bytes == 512


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_dot:1:1:1:dA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("polkadot-remark://")
    assert await adapter.delete_chunk(ref)
