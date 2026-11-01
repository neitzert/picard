import asyncio, os
import pytest
from picard.adapters.dear_systems_note_adapter import DearSystemsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DEAR_SYSTEMS_TOKEN"),
    reason="DEAR_SYSTEMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DEAR_SYSTEMS_TOKEN"), reason="DEAR_SYSTEMS_TOKEN not set")


def test_dear_systems_note_round_trip():
    async def _run():
        a = DearSystemsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dear-systems-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DEAR_SYSTEMS_TOKEN"), reason="DEAR_SYSTEMS_TOKEN not set")


def test_dear_systems_note_health():
    async def _run():
        a = DearSystemsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
