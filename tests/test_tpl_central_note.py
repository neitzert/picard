import asyncio, os
import pytest
from picard.adapters.tpl_central_note_adapter import TplCentralNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TPL_CENTRAL_TOKEN"),
    reason="TPL_CENTRAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TPL_CENTRAL_TOKEN"), reason="TPL_CENTRAL_TOKEN not set")


def test_tpl_central_note_round_trip():
    async def _run():
        a = TplCentralNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tpl-central-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TPL_CENTRAL_TOKEN"), reason="TPL_CENTRAL_TOKEN not set")


def test_tpl_central_note_health():
    async def _run():
        a = TplCentralNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
