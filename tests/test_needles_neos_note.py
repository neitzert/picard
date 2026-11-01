import asyncio, os
import pytest
from picard.adapters.needles_neos_note_adapter import NeedlesNeosNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEEDLES_NEOS_TOKEN"),
    reason="NEEDLES_NEOS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NEEDLES_NEOS_TOKEN"), reason="NEEDLES_NEOS_TOKEN not set")


def test_needles_neos_note_round_trip():
    async def _run():
        a = NeedlesNeosNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "needles-neos-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NEEDLES_NEOS_TOKEN"), reason="NEEDLES_NEOS_TOKEN not set")


def test_needles_neos_note_health():
    async def _run():
        a = NeedlesNeosNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
