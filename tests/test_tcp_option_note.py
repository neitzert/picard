import asyncio, os
import pytest
from picard.adapters.tcp_option_note_adapter import TcpOptionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TCP_OPTION_TOKEN"),
    reason="TCP_OPTION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TCP_OPTION_TOKEN"), reason="TCP_OPTION_TOKEN not set")


def test_tcp_option_note_round_trip():
    async def _run():
        a = TcpOptionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tcp-option-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TCP_OPTION_TOKEN"), reason="TCP_OPTION_TOKEN not set")


def test_tcp_option_note_health():
    async def _run():
        a = TcpOptionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
