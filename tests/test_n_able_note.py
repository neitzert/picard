import asyncio, os
import pytest
from picard.adapters.n_able_note_adapter import NAbleNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("N_ABLE_TOKEN"),
    reason="N_ABLE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("N_ABLE_TOKEN"), reason="N_ABLE_TOKEN not set")

def test_n_able_note_round_trip():
    async def _run():
        a = NAbleNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "n-able-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("N_ABLE_TOKEN"), reason="N_ABLE_TOKEN not set")

def test_n_able_note_health():
    async def _run():
        a = NAbleNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
