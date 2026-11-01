import asyncio, os
import pytest
from picard.adapters.dns_dnskey_note_adapter import DnsDnskeyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DNS_NAMESERVER"),
    reason="DNS_NAMESERVER not set",
)



@pytest.mark.skipif(not os.getenv("DNS_DNSKEY_TOKEN"), reason="DNS_DNSKEY_TOKEN not set")


def test_dns_dnskey_note_round_trip():
    async def _run():
        a = DnsDnskeyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dns-dnskey-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DNS_DNSKEY_TOKEN"), reason="DNS_DNSKEY_TOKEN not set")


def test_dns_dnskey_note_health():
    async def _run():
        a = DnsDnskeyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
