import asyncio, os
import pytest
from picard.adapters.cova_pos_note_adapter import CovaPosNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COVA_POS_TOKEN"),
    reason="COVA_POS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COVA_POS_TOKEN"), reason="COVA_POS_TOKEN not set")


def test_cova_pos_note_round_trip():
    async def _run():
        a = CovaPosNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cova-pos-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COVA_POS_TOKEN"), reason="COVA_POS_TOKEN not set")


def test_cova_pos_note_health():
    async def _run():
        a = CovaPosNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
