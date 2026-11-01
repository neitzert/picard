import asyncio, os
import pytest
from picard.adapters.framer_note_2_adapter import FramerNote2Adapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FRAMER_2_TOKEN"),
    reason="FRAMER_2_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FRAMER_2_TOKEN"), reason="FRAMER_2_TOKEN not set")


def test_framer_note_2_round_trip():
    async def _run():
        a = FramerNote2Adapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "framer-note-2"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FRAMER_2_TOKEN"), reason="FRAMER_2_TOKEN not set")


def test_framer_note_2_health():
    async def _run():
        a = FramerNote2Adapter()
        assert await a.health_check()
    asyncio.run(_run())
