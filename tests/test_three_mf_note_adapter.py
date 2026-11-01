import asyncio, os
import pytest
from picard.adapters.three_mf_note_adapter import ThreeMfNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("THREE_MF_TOKEN"),
    reason="THREE_MF_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("THREE_MF_TOKEN"), reason="THREE_MF_TOKEN not set")


def test_three_mf_note_round_trip():
    async def _run():
        a = ThreeMfNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "three-mf-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("THREE_MF_TOKEN"), reason="THREE_MF_TOKEN not set")


def test_three_mf_note_health():
    async def _run():
        a = ThreeMfNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
