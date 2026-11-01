import asyncio, os
import pytest
from picard.adapters.erlang_app_note_adapter import ErlangAppNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ERLANG_APP_TOKEN"),
    reason="ERLANG_APP_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ERLANG_APP_TOKEN"), reason="ERLANG_APP_TOKEN not set")

def test_erlang_app_note_round_trip():
    async def _run():
        a = ErlangAppNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "erlang-app-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ERLANG_APP_TOKEN"), reason="ERLANG_APP_TOKEN not set")

def test_erlang_app_note_health():
    async def _run():
        a = ErlangAppNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
