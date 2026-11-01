import asyncio, os
import pytest
from picard.adapters.davinci_resolve_note_adapter import DavinciResolveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DAVINCI_RESOLVE_TOKEN"),
    reason="DAVINCI_RESOLVE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DAVINCI_RESOLVE_TOKEN"), reason="DAVINCI_RESOLVE_TOKEN not set")


def test_davinci_resolve_note_round_trip():
    async def _run():
        a = DavinciResolveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "davinci-resolve-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DAVINCI_RESOLVE_TOKEN"), reason="DAVINCI_RESOLVE_TOKEN not set")


def test_davinci_resolve_note_health():
    async def _run():
        a = DavinciResolveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
