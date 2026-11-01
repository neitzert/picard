import asyncio, os
import pytest
from picard.adapters.sai_note_adapter import SaiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAI_TOKEN"),
    reason="SAI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SAI_TOKEN"), reason="SAI_TOKEN not set")


def test_sai_note_round_trip():
    async def _run():
        a = SaiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sai-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAI_TOKEN"), reason="SAI_TOKEN not set")


def test_sai_note_health():
    async def _run():
        a = SaiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
