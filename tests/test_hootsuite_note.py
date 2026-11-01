import asyncio, os
import pytest
from picard.adapters.hootsuite_note_adapter import HootsuiteNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HOOTSUITE_TOKEN"),
    reason="HOOTSUITE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HOOTSUITE_TOKEN"), reason="HOOTSUITE_TOKEN not set")


def test_hootsuite_note_round_trip():
    async def _run():
        a = HootsuiteNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hootsuite-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HOOTSUITE_TOKEN"), reason="HOOTSUITE_TOKEN not set")


def test_hootsuite_note_health():
    async def _run():
        a = HootsuiteNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
