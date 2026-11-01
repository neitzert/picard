import asyncio, os
import pytest
from picard.adapters.ez_lynx_note_adapter import EzLynxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EZ_LYNX_TOKEN"),
    reason="EZ_LYNX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EZ_LYNX_TOKEN"), reason="EZ_LYNX_TOKEN not set")


def test_ez_lynx_note_round_trip():
    async def _run():
        a = EzLynxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ez-lynx-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EZ_LYNX_TOKEN"), reason="EZ_LYNX_TOKEN not set")


def test_ez_lynx_note_health():
    async def _run():
        a = EzLynxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
