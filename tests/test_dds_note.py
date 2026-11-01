import asyncio, os
import pytest
from picard.adapters.dds_note_adapter import DdsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DDS_TOKEN"),
    reason="DDS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DDS_TOKEN"), reason="DDS_TOKEN not set")


def test_dds_note_round_trip():
    async def _run():
        a = DdsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dds-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DDS_TOKEN"), reason="DDS_TOKEN not set")


def test_dds_note_health():
    async def _run():
        a = DdsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
