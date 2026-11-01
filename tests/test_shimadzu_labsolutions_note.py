import asyncio, os
import pytest
from picard.adapters.shimadzu_labsolutions_note_adapter import ShimadzuLabsolutionsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SHIMADZU_LABSOLUTIONS_TOKEN"),
    reason="SHIMADZU_LABSOLUTIONS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SHIMADZU_LABSOLUTIONS_TOKEN"), reason="SHIMADZU_LABSOLUTIONS_TOKEN not set")


def test_shimadzu_labsolutions_note_round_trip():
    async def _run():
        a = ShimadzuLabsolutionsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "shimadzu-labsolutions-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SHIMADZU_LABSOLUTIONS_TOKEN"), reason="SHIMADZU_LABSOLUTIONS_TOKEN not set")


def test_shimadzu_labsolutions_note_health():
    async def _run():
        a = ShimadzuLabsolutionsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
