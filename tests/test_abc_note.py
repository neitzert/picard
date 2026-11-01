import asyncio, os
import pytest
from picard.adapters.abc_note_adapter import AbcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ABC_TOKEN"),
    reason="ABC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ABC_TOKEN"), reason="ABC_TOKEN not set")


def test_abc_note_round_trip():
    async def _run():
        a = AbcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "abc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ABC_TOKEN"), reason="ABC_TOKEN not set")


def test_abc_note_health():
    async def _run():
        a = AbcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
