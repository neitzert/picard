import asyncio, os
import pytest
from picard.adapters.dns_hip_note_adapter import DnsHipNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DNS_NAMESERVER"),
    reason="DNS_NAMESERVER not set",
)



@pytest.mark.skipif(not os.getenv("DNS_HIP_TOKEN"), reason="DNS_HIP_TOKEN not set")


def test_dns_hip_note_round_trip():
    async def _run():
        a = DnsHipNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dns-hip-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DNS_HIP_TOKEN"), reason="DNS_HIP_TOKEN not set")


def test_dns_hip_note_health():
    async def _run():
        a = DnsHipNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
