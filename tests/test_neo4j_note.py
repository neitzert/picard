import asyncio, os
import pytest
from picard.adapters.neo4j_note_adapter import Neo4jNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEO4J_URI"),
    reason="NEO4J_URI not set",
)



@pytest.mark.skipif(not os.getenv("NEO4J_TOKEN"), reason="NEO4J_TOKEN not set")


def test_neo4j_note_round_trip():
    async def _run():
        a = Neo4jNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "neo4j-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NEO4J_TOKEN"), reason="NEO4J_TOKEN not set")


def test_neo4j_note_health():
    async def _run():
        a = Neo4jNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
