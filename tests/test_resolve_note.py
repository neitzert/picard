import asyncio, os
import pytest
from picard.adapters.resolve_note_adapter import ResolveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RESOLVE_TOKEN"),
    reason="RESOLVE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RESOLVE_TOKEN"), reason="RESOLVE_TOKEN not set")

def test_resolve_note_round_trip():
    async def _run():
        a = ResolveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "resolve-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RESOLVE_TOKEN"), reason="RESOLVE_TOKEN not set")

def test_resolve_note_health():
    async def _run():
        a = ResolveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
