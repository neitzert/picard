import asyncio, os
import pytest
from picard.adapters.ip_option_note_adapter import IpOptionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IP_OPTION_TOKEN"),
    reason="IP_OPTION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IP_OPTION_TOKEN"), reason="IP_OPTION_TOKEN not set")


def test_ip_option_note_round_trip():
    async def _run():
        a = IpOptionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ip-option-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IP_OPTION_TOKEN"), reason="IP_OPTION_TOKEN not set")


def test_ip_option_note_health():
    async def _run():
        a = IpOptionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
