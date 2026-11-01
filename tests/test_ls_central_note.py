import asyncio, os
import pytest
from picard.adapters.ls_central_note_adapter import LsCentralNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LS_CENTRAL_TOKEN"),
    reason="LS_CENTRAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LS_CENTRAL_TOKEN"), reason="LS_CENTRAL_TOKEN not set")


def test_ls_central_note_round_trip():
    async def _run():
        a = LsCentralNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ls-central-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LS_CENTRAL_TOKEN"), reason="LS_CENTRAL_TOKEN not set")


def test_ls_central_note_health():
    async def _run():
        a = LsCentralNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
