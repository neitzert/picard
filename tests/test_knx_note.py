import asyncio, os
import pytest
from picard.adapters.knx_note_adapter import KnxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KNX_HOST"),
    reason="KNX_HOST not set",
)



@pytest.mark.skipif(not os.getenv("KNX_TOKEN"), reason="KNX_TOKEN not set")


def test_knx_note_round_trip():
    async def _run():
        a = KnxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "knx-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KNX_TOKEN"), reason="KNX_TOKEN not set")


def test_knx_note_health():
    async def _run():
        a = KnxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
