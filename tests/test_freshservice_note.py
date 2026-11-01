import asyncio, os
import pytest
from picard.adapters.freshservice_note_adapter import FreshserviceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FRESHSERVICE_KEY"),
    reason="FRESHSERVICE_KEY not set",
)



@pytest.mark.skipif(not os.getenv("FRESHSERVICE_KEY"), reason="FRESHSERVICE_KEY not set")


def test_freshservice_note_round_trip():
    async def _run():
        a = FreshserviceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "freshservice-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FRESHSERVICE_KEY"), reason="FRESHSERVICE_KEY not set")


def test_freshservice_note_health():
    async def _run():
        a = FreshserviceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
