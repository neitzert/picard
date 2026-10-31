"""Tests for HederaMemoAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("HEDERA_ACCOUNT_ID") or not os.getenv("HEDERA_PRIVATE_KEY"),
    reason="HEDERA_ACCOUNT_ID and HEDERA_PRIVATE_KEY not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.hedera_memo_adapter import HederaMemoAdapter
    return HederaMemoAdapter(
        account_id=os.getenv("HEDERA_ACCOUNT_ID", ""),
        private_key=os.getenv("HEDERA_PRIVATE_KEY", ""),
        network="testnet",
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "hedera-tx-memo"
    assert p.max_chunk_bytes == 100


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:man_hmemo:1:1:1:dA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("hedera-tx-memo://")
    assert await adapter.delete_chunk(ref)
