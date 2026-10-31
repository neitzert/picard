import asyncio
import os

import pytest

from picard.adapters.testflight_note_adapter import TFNoteAdapter

pytestmark = pytest.mark.skipif(
    not os.environ.get("TESTFLIGHT_TOKEN"),
    reason="TESTFLIGHT_TOKEN not set",
)


def test_testflight_note_round_trip():
    async def _run():
        a = TFNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "testflight-note"
        out = await a.read_chunk(ref)
        assert "PCHK:2:test123" in out
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_testflight_note_health():
    async def _run():
        a = TFNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
