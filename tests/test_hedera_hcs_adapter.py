"""Tests for HederaHCSAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("HEDERA_ACCOUNT_ID") or not os.getenv("HEDERA_PRIVATE_KEY") or not os.getenv("HEDERA_TOPIC_ID"),
    reason="HEDERA_ACCOUNT_ID, HEDERA_PRIVATE_KEY, HEDERA_TOPIC_ID not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.hedera_hcs_adapter import HederaHCSAdapter
    return HederaHCSAdapter(
        account_id=os.getenv("HEDERA_ACCOUNT_ID", ""),
        private_key=os.getenv("HEDERA_PRIVATE_KEY", ""),
        topic_id=os.getenv("HEDERA_TOPIC_ID", ""),
        network="testnet",
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "hedera-hcs"
    assert p.max_chunk_bytes == 6144


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_hcs:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("hedera-hcs://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
