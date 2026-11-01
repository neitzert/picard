import asyncio, os
import pytest
from picard.adapters.validately_note_adapter import ValidatelyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VALIDATELY_TOKEN"),
    reason="VALIDATELY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("VALIDATELY_TOKEN"), reason="VALIDATELY_TOKEN not set")

def test_validately_note_round_trip():
    async def _run():
        a = ValidatelyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "validately-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("VALIDATELY_TOKEN"), reason="VALIDATELY_TOKEN not set")

def test_validately_note_health():
    async def _run():
        a = ValidatelyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
