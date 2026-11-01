import asyncio, os
import pytest
from picard.adapters.spark_note_adapter import SparkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPARK_HOST"),
    reason="SPARK_HOST not set",
)


@pytest.mark.skipif(not os.getenv("SPARK_TOKEN"), reason="SPARK_TOKEN not set")

def test_spark_note_round_trip():
    async def _run():
        a = SparkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "spark-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SPARK_TOKEN"), reason="SPARK_TOKEN not set")

def test_spark_note_health():
    async def _run():
        a = SparkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
