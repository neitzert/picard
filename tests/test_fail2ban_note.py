import asyncio, os
import pytest
from picard.adapters.fail2ban_note_adapter import Fail2banNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FAIL2BAN_TOKEN"),
    reason="FAIL2BAN_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FAIL2BAN_TOKEN"), reason="FAIL2BAN_TOKEN not set")

def test_fail2ban_note_round_trip():
    async def _run():
        a = Fail2banNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fail2ban-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FAIL2BAN_TOKEN"), reason="FAIL2BAN_TOKEN not set")

def test_fail2ban_note_health():
    async def _run():
        a = Fail2banNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
