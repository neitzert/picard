import asyncio, os
import pytest
from picard.adapters.exari_note_adapter import ExariNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EXARI_TOKEN"),
    reason="EXARI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EXARI_TOKEN"), reason="EXARI_TOKEN not set")


def test_exari_note_round_trip():
    async def _run():
        a = ExariNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "exari-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EXARI_TOKEN"), reason="EXARI_TOKEN not set")


def test_exari_note_health():
    async def _run():
        a = ExariNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
