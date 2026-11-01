import asyncio, os
import pytest
from picard.adapters.costar_note_adapter import CostarNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COSTAR_TOKEN"),
    reason="COSTAR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COSTAR_TOKEN"), reason="COSTAR_TOKEN not set")


def test_costar_note_round_trip():
    async def _run():
        a = CostarNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "costar-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COSTAR_TOKEN"), reason="COSTAR_TOKEN not set")


def test_costar_note_health():
    async def _run():
        a = CostarNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
