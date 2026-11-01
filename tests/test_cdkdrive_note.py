import asyncio, os
import pytest
from picard.adapters.cdkdrive_note_adapter import CdkdriveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CDKDRIVE_TOKEN"),
    reason="CDKDRIVE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CDKDRIVE_TOKEN"), reason="CDKDRIVE_TOKEN not set")

def test_cdkdrive_note_round_trip():
    async def _run():
        a = CdkdriveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cdkdrive-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CDKDRIVE_TOKEN"), reason="CDKDRIVE_TOKEN not set")

def test_cdkdrive_note_health():
    async def _run():
        a = CdkdriveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
