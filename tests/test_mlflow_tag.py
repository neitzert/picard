import asyncio, os
import pytest
from picard.adapters.mlflow_tag_adapter import MlflowTagAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MLFLOW_HOST"),
    reason="MLFLOW_HOST not set",
)



@pytest.mark.skipif(not os.getenv("MLFLOW_TAG_TOKEN"), reason="MLFLOW_TAG_TOKEN not set")


def test_mlflow_tag_round_trip():
    async def _run():
        a = MlflowTagAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mlflow-tag"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MLFLOW_TAG_TOKEN"), reason="MLFLOW_TAG_TOKEN not set")


def test_mlflow_tag_health():
    async def _run():
        a = MlflowTagAdapter()
        assert await a.health_check()
    asyncio.run(_run())
