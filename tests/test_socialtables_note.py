import asyncio, os
import pytest
from picard.adapters.socialtables_note_adapter import SocialtablesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SOCIALTABLES_TOKEN"),
    reason="SOCIALTABLES_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SOCIALTABLES_TOKEN"), reason="SOCIALTABLES_TOKEN not set")

def test_socialtables_note_round_trip():
    async def _run():
        a = SocialtablesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "socialtables-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SOCIALTABLES_TOKEN"), reason="SOCIALTABLES_TOKEN not set")

def test_socialtables_note_health():
    async def _run():
        a = SocialtablesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
