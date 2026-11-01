import asyncio, os
import pytest
from picard.adapters.dns_rrsig_note_adapter import DnsRrsigNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DNS_NAMESERVER"),
    reason="DNS_NAMESERVER not set",
)



@pytest.mark.skipif(not os.getenv("DNS_RRSIG_TOKEN"), reason="DNS_RRSIG_TOKEN not set")


def test_dns_rrsig_note_round_trip():
    async def _run():
        a = DnsRrsigNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dns-rrsig-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DNS_RRSIG_TOKEN"), reason="DNS_RRSIG_TOKEN not set")


def test_dns_rrsig_note_health():
    async def _run():
        a = DnsRrsigNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
