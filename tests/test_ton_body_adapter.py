"""Tests for TONBodyAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("TON_MNEMONICS"),
    reason="TON_MNEMONICS not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.ton_body_adapter import TONBodyAdapter
    mnemonics = os.getenv("TON_MNEMONICS", "").split()
    return TONBodyAdapter(
        mnemonics=mnemonics,
        api_key=os.getenv("TON_API_KEY", ""),
        network="testnet",
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "ton-body"
    assert p.max_chunk_bytes == 127


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manif_ton:1:1:1:dA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("ton-body://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
