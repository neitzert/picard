import asyncio, os
import pytest
from picard.adapters.supabase_note_adapter import SupabaseNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SUPABASE_TOKEN"),
    reason="SUPABASE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SUPABASE_TOKEN"), reason="SUPABASE_TOKEN not set")


def test_supabase_note_round_trip():
    async def _run():
        a = SupabaseNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "supabase-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SUPABASE_TOKEN"), reason="SUPABASE_TOKEN not set")


def test_supabase_note_health():
    async def _run():
        a = SupabaseNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
