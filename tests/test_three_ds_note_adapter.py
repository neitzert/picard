import asyncio, os
import pytest
from picard.adapters.three_ds_note_adapter import ThreeDsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("THREE_DS_TOKEN"),
    reason="THREE_DS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("THREE_DS_TOKEN"), reason="THREE_DS_TOKEN not set")


def test_three_ds_note_round_trip():
    async def _run():
        a = ThreeDsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "three-ds-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("THREE_DS_TOKEN"), reason="THREE_DS_TOKEN not set")


def test_three_ds_note_health():
    async def _run():
        a = ThreeDsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
