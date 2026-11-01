import asyncio, os
import pytest
from picard.adapters.systemd_timer_note_adapter import SystemdTimerNoteAdapter
import os

pytestmark = pytest.mark.skip(reason="requires Linux kernel features")


@pytest.mark.skipif(not os.getenv("SYSTEMD_TIMER_TOKEN"), reason="SYSTEMD_TIMER_TOKEN not set")

def test_systemd_timer_note_round_trip():
    async def _run():
        a = SystemdTimerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "systemd-timer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SYSTEMD_TIMER_TOKEN"), reason="SYSTEMD_TIMER_TOKEN not set")

def test_systemd_timer_note_health():
    async def _run():
        a = SystemdTimerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
