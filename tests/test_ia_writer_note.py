import asyncio, os
import pytest
from picard.adapters.ia_writer_note_adapter import IaWriterNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IA_WRITER_TOKEN"),
    reason="IA_WRITER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IA_WRITER_TOKEN"), reason="IA_WRITER_TOKEN not set")


def test_ia_writer_note_round_trip():
    async def _run():
        a = IaWriterNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ia-writer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IA_WRITER_TOKEN"), reason="IA_WRITER_TOKEN not set")


def test_ia_writer_note_health():
    async def _run():
        a = IaWriterNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
