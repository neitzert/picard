import asyncio, os
import pytest
from picard.adapters.neptune_ai_note_adapter import NeptuneAiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEPTUNE_AI_TOKEN"),
    reason="NEPTUNE_AI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NEPTUNE_AI_TOKEN"), reason="NEPTUNE_AI_TOKEN not set")


def test_neptune_ai_note_round_trip():
    async def _run():
        a = NeptuneAiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "neptune-ai-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NEPTUNE_AI_TOKEN"), reason="NEPTUNE_AI_TOKEN not set")


def test_neptune_ai_note_health():
    async def _run():
        a = NeptuneAiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
