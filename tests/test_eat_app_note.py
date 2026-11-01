import asyncio, os
import pytest
from picard.adapters.eat_app_note_adapter import EatAppNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EAT_APP_TOKEN"),
    reason="EAT_APP_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("EAT_APP_TOKEN"), reason="EAT_APP_TOKEN not set")

def test_eat_app_note_round_trip():
    async def _run():
        a = EatAppNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "eat-app-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("EAT_APP_TOKEN"), reason="EAT_APP_TOKEN not set")

def test_eat_app_note_health():
    async def _run():
        a = EatAppNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
