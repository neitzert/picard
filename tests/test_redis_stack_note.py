import asyncio, os
import pytest
from picard.adapters.redis_stack_note_adapter import RedisStackNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("REDIS_URL"),
    reason="REDIS_URL not set",
)



@pytest.mark.skipif(not os.getenv("REDIS_STACK_TOKEN"), reason="REDIS_STACK_TOKEN not set")


def test_redis_stack_note_round_trip():
    async def _run():
        a = RedisStackNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "redis-stack-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("REDIS_STACK_TOKEN"), reason="REDIS_STACK_TOKEN not set")


def test_redis_stack_note_health():
    async def _run():
        a = RedisStackNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
