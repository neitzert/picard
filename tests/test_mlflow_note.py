import asyncio, os
import pytest
from picard.adapters.mlflow_note_adapter import MlflowNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MLFLOW_HOST"),
    reason="MLFLOW_HOST not set",
)


@pytest.mark.skipif(not os.getenv("MLFLOW_TOKEN"), reason="MLFLOW_TOKEN not set")

def test_mlflow_note_round_trip():
    async def _run():
        a = MlflowNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mlflow-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MLFLOW_TOKEN"), reason="MLFLOW_TOKEN not set")

def test_mlflow_note_health():
    async def _run():
        a = MlflowNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
