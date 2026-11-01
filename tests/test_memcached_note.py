import asyncio, os
import pytest
from picard.adapters.memcached_note_adapter import MemcachedNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MEMCACHED_HOST"),
    reason="MEMCACHED_HOST not set",
)



@pytest.mark.skipif(not os.getenv("MEMCACHED_TOKEN"), reason="MEMCACHED_TOKEN not set")


def test_memcached_note_round_trip():
    async def _run():
        a = MemcachedNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "memcached-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MEMCACHED_TOKEN"), reason="MEMCACHED_TOKEN not set")


def test_memcached_note_health():
    async def _run():
        a = MemcachedNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
