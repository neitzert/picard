import asyncio, os
import pytest
from picard.adapters.ntp_note_adapter import NtpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NTP_SERVER"),
    reason="NTP_SERVER not set",
)



@pytest.mark.skipif(not os.getenv("NTP_TOKEN"), reason="NTP_TOKEN not set")


def test_ntp_note_round_trip():
    async def _run():
        a = NtpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ntp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NTP_TOKEN"), reason="NTP_TOKEN not set")


def test_ntp_note_health():
    async def _run():
        a = NtpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
