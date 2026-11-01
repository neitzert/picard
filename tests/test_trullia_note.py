import asyncio, os
import pytest
from picard.adapters.trullia_note_adapter import TrulliaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TRULLIA_TOKEN"),
    reason="TRULLIA_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("TRULLIA_TOKEN"), reason="TRULLIA_TOKEN not set")

def test_trullia_note_round_trip():
    async def _run():
        a = TrulliaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "trullia-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("TRULLIA_TOKEN"), reason="TRULLIA_TOKEN not set")

def test_trullia_note_health():
    async def _run():
        a = TrulliaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
