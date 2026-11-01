import asyncio, os
import pytest
from picard.adapters.dhcp_option_note_adapter import DhcpOptionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DHCP_INTERFACE"),
    reason="DHCP_INTERFACE not set",
)


@pytest.mark.skipif(not os.getenv("DHCP_OPTION_TOKEN"), reason="DHCP_OPTION_TOKEN not set")

def test_dhcp_option_note_round_trip():
    async def _run():
        a = DhcpOptionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dhcp-option-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DHCP_OPTION_TOKEN"), reason="DHCP_OPTION_TOKEN not set")

def test_dhcp_option_note_health():
    async def _run():
        a = DhcpOptionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
