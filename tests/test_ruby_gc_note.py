import asyncio, os
import pytest
from picard.adapters.ruby_gc_note_adapter import RubyGcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RUBY_GC_TOKEN"),
    reason="RUBY_GC_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RUBY_GC_TOKEN"), reason="RUBY_GC_TOKEN not set")

def test_ruby_gc_note_round_trip():
    async def _run():
        a = RubyGcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ruby-gc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RUBY_GC_TOKEN"), reason="RUBY_GC_TOKEN not set")

def test_ruby_gc_note_health():
    async def _run():
        a = RubyGcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
