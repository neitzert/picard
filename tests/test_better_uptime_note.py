import asyncio, os
import pytest
from picard.adapters.better_uptime_note_adapter import BetterUptimeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BETTER_UPTIME_TOKEN"),
    reason="BETTER_UPTIME_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("BETTER_UPTIME_TOKEN"), reason="BETTER_UPTIME_TOKEN not set")

def test_better_uptime_note_round_trip():
    async def _run():
        a = BetterUptimeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "better-uptime-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BETTER_UPTIME_TOKEN"), reason="BETTER_UPTIME_TOKEN not set")

def test_better_uptime_note_health():
    async def _run():
        a = BetterUptimeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
