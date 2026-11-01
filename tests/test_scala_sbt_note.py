import asyncio, os
import pytest
from picard.adapters.scala_sbt_note_adapter import ScalaSbtNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SCALA_SBT_TOKEN"),
    reason="SCALA_SBT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SCALA_SBT_TOKEN"), reason="SCALA_SBT_TOKEN not set")

def test_scala_sbt_note_round_trip():
    async def _run():
        a = ScalaSbtNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "scala-sbt-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SCALA_SBT_TOKEN"), reason="SCALA_SBT_TOKEN not set")

def test_scala_sbt_note_health():
    async def _run():
        a = ScalaSbtNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
