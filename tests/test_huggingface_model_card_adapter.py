"""Tests for huggingface_model_card_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("HF_TOKEN"),
    reason="HF_TOKEN not set",
)

from picard.adapters.huggingface_model_card_adapter import HuggingfaceModelCardAdapter

CHUNK = "PCHK:2:hfmodelmanifest:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return HuggingfaceModelCardAdapter(
        hf_token=os.getenv("HF_TOKEN", ""),
        repo_id=os.getenv("HF_MODEL_REPO_ID", ""),
    )


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
    asyncio.run(run())


def test_health_check():
    async def run():
        return await HuggingfaceModelCardAdapter().health_check()
    assert asyncio.run(run())
