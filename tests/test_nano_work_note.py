import asyncio, os
import pytest
from picard.adapters.nano_work_note_adapter import NanoWorkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NANO_WORK_TOKEN"),
    reason="NANO_WORK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NANO_WORK_TOKEN"), reason="NANO_WORK_TOKEN not set")


def test_nano_work_note_round_trip():
    async def _run():
        a = NanoWorkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nano-work-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NANO_WORK_TOKEN"), reason="NANO_WORK_TOKEN not set")


def test_nano_work_note_health():
    async def _run():
        a = NanoWorkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
