import asyncio, os
import pytest
from picard.adapters.telarix_note_adapter import TelarixNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TELARIX_TOKEN"),
    reason="TELARIX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TELARIX_TOKEN"), reason="TELARIX_TOKEN not set")


def test_telarix_note_round_trip():
    async def _run():
        a = TelarixNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "telarix-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TELARIX_TOKEN"), reason="TELARIX_TOKEN not set")


def test_telarix_note_health():
    async def _run():
        a = TelarixNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
