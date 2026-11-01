import asyncio, os
import pytest
from picard.adapters.weights_biases_note_adapter import WeightsBiasesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WEIGHTS_BIASES_TOKEN"),
    reason="WEIGHTS_BIASES_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WEIGHTS_BIASES_TOKEN"), reason="WEIGHTS_BIASES_TOKEN not set")

def test_weights_biases_note_round_trip():
    async def _run():
        a = WeightsBiasesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "weights-biases-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WEIGHTS_BIASES_TOKEN"), reason="WEIGHTS_BIASES_TOKEN not set")

def test_weights_biases_note_health():
    async def _run():
        a = WeightsBiasesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
