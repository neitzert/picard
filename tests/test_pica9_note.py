import asyncio, os
import pytest
from picard.adapters.pica9_note_adapter import Pica9NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PICA9_TOKEN"),
    reason="PICA9_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PICA9_TOKEN"), reason="PICA9_TOKEN not set")


def test_pica9_note_round_trip():
    async def _run():
        a = Pica9NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pica9-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PICA9_TOKEN"), reason="PICA9_TOKEN not set")


def test_pica9_note_health():
    async def _run():
        a = Pica9NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
