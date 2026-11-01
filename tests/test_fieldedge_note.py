import asyncio, os
import pytest
from picard.adapters.fieldedge_note_adapter import FieldedgeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIELDEDGE_TOKEN"),
    reason="FIELDEDGE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FIELDEDGE_TOKEN"), reason="FIELDEDGE_TOKEN not set")


def test_fieldedge_note_round_trip():
    async def _run():
        a = FieldedgeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fieldedge-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FIELDEDGE_TOKEN"), reason="FIELDEDGE_TOKEN not set")


def test_fieldedge_note_health():
    async def _run():
        a = FieldedgeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
