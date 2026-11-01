import asyncio, os
import pytest
from picard.adapters.m2v_note_adapter import M2vNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("M2V_TOKEN"),
    reason="M2V_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("M2V_TOKEN"), reason="M2V_TOKEN not set")


def test_m2v_note_round_trip():
    async def _run():
        a = M2vNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "m2v-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("M2V_TOKEN"), reason="M2V_TOKEN not set")


def test_m2v_note_health():
    async def _run():
        a = M2vNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
