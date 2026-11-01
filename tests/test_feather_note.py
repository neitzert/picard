import asyncio, os
import pytest
from picard.adapters.feather_note_adapter import FeatherNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FEATHER_TOKEN"),
    reason="FEATHER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FEATHER_TOKEN"), reason="FEATHER_TOKEN not set")


def test_feather_note_round_trip():
    async def _run():
        a = FeatherNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "feather-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FEATHER_TOKEN"), reason="FEATHER_TOKEN not set")


def test_feather_note_health():
    async def _run():
        a = FeatherNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
