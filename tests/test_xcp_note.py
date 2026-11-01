import asyncio, os
import pytest
from picard.adapters.xcp_note_adapter import XcpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("XCP_TOKEN"),
    reason="XCP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("XCP_TOKEN"), reason="XCP_TOKEN not set")


def test_xcp_note_round_trip():
    async def _run():
        a = XcpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "xcp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("XCP_TOKEN"), reason="XCP_TOKEN not set")


def test_xcp_note_health():
    async def _run():
        a = XcpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
