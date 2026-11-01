import asyncio, os
import pytest
from picard.adapters.ingram_spark_note_adapter import IngramSparkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPARK_HOST"),
    reason="SPARK_HOST not set",
)


@pytest.mark.skipif(not os.getenv("INGRAM_SPARK_TOKEN"), reason="INGRAM_SPARK_TOKEN not set")

def test_ingram_spark_note_round_trip():
    async def _run():
        a = IngramSparkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ingram-spark-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("INGRAM_SPARK_TOKEN"), reason="INGRAM_SPARK_TOKEN not set")

def test_ingram_spark_note_health():
    async def _run():
        a = IngramSparkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
