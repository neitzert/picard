import asyncio, os
import pytest
from picard.adapters.dae_note_adapter import DaeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DAE_TOKEN"),
    reason="DAE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DAE_TOKEN"), reason="DAE_TOKEN not set")


def test_dae_note_round_trip():
    async def _run():
        a = DaeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dae-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DAE_TOKEN"), reason="DAE_TOKEN not set")


def test_dae_note_health():
    async def _run():
        a = DaeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
