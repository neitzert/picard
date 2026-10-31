"""Tests for AlgorandNoteAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("ALGORAND_PRIVATE_KEY"),
    reason="ALGORAND_PRIVATE_KEY not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.algorand_note_adapter import AlgorandNoteAdapter
    return AlgorandNoteAdapter(
        private_key=os.getenv("ALGORAND_PRIVATE_KEY", ""),
        algod_address=os.getenv("ALGORAND_NODE_URL", "https://testnet-api.algonode.cloud"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "algorand-note"
    assert p.max_chunk_bytes == 1024


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_algo:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("algorand-note://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
