import asyncio, os
import pytest
from picard.adapters.dagster_note_adapter import DagsterNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DAGSTER_TOKEN"),
    reason="DAGSTER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DAGSTER_TOKEN"), reason="DAGSTER_TOKEN not set")


def test_dagster_note_round_trip():
    async def _run():
        a = DagsterNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dagster-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DAGSTER_TOKEN"), reason="DAGSTER_TOKEN not set")


def test_dagster_note_health():
    async def _run():
        a = DagsterNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
