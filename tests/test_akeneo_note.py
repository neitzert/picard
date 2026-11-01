import asyncio, os
import pytest
from picard.adapters.akeneo_note_adapter import AkeneoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AKENEO_TOKEN"),
    reason="AKENEO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AKENEO_TOKEN"), reason="AKENEO_TOKEN not set")

def test_akeneo_note_round_trip():
    async def _run():
        a = AkeneoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "akeneo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AKENEO_TOKEN"), reason="AKENEO_TOKEN not set")

def test_akeneo_note_health():
    async def _run():
        a = AkeneoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
