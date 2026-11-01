import asyncio, os
import pytest
from picard.adapters.mongodb_atlas_note_adapter import MongodbAtlasNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MONGODB_URI"),
    reason="MONGODB_URI not set",
)



@pytest.mark.skipif(not os.getenv("ATLAS_TOKEN"), reason="ATLAS_TOKEN not set")


def test_mongodb_atlas_note_round_trip():
    async def _run():
        a = MongodbAtlasNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mongodb-atlas-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ATLAS_TOKEN"), reason="ATLAS_TOKEN not set")


def test_mongodb_atlas_note_health():
    async def _run():
        a = MongodbAtlasNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
