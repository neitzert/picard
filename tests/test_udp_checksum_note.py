import asyncio, os
import pytest
from picard.adapters.udp_checksum_note_adapter import UdpChecksumNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("UDP_CHECKSUM_TOKEN"),
    reason="UDP_CHECKSUM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("UDP_CHECKSUM_TOKEN"), reason="UDP_CHECKSUM_TOKEN not set")


def test_udp_checksum_note_round_trip():
    async def _run():
        a = UdpChecksumNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "udp-checksum-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("UDP_CHECKSUM_TOKEN"), reason="UDP_CHECKSUM_TOKEN not set")


def test_udp_checksum_note_health():
    async def _run():
        a = UdpChecksumNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
