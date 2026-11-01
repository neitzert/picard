import asyncio, os
import pytest
from picard.adapters.uds_note_adapter import UdsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("UDS_TOKEN"),
    reason="UDS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("UDS_TOKEN"), reason="UDS_TOKEN not set")


def test_uds_note_round_trip():
    async def _run():
        a = UdsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "uds-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("UDS_TOKEN"), reason="UDS_TOKEN not set")


def test_uds_note_health():
    async def _run():
        a = UdsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
