import asyncio, os
import pytest
from picard.adapters.dns_uri_note_adapter import DnsUriNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DNS_NAMESERVER"),
    reason="DNS_NAMESERVER not set",
)



@pytest.mark.skipif(not os.getenv("DNS_URI_TOKEN"), reason="DNS_URI_TOKEN not set")


def test_dns_uri_note_round_trip():
    async def _run():
        a = DnsUriNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dns-uri-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DNS_URI_TOKEN"), reason="DNS_URI_TOKEN not set")


def test_dns_uri_note_health():
    async def _run():
        a = DnsUriNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
