import asyncio, os
import pytest
from picard.adapters.comet_ml_note_adapter import CometMlNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COMET_ML_TOKEN"),
    reason="COMET_ML_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COMET_ML_TOKEN"), reason="COMET_ML_TOKEN not set")


def test_comet_ml_note_round_trip():
    async def _run():
        a = CometMlNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "comet-ml-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COMET_ML_TOKEN"), reason="COMET_ML_TOKEN not set")


def test_comet_ml_note_health():
    async def _run():
        a = CometMlNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
