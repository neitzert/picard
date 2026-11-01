import asyncio, os
import pytest
from picard.adapters.oembed_note_adapter import OembedNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OEMBED_TOKEN"),
    reason="OEMBED_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OEMBED_TOKEN"), reason="OEMBED_TOKEN not set")


def test_oembed_note_round_trip():
    async def _run():
        a = OembedNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "oembed-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OEMBED_TOKEN"), reason="OEMBED_TOKEN not set")


def test_oembed_note_health():
    async def _run():
        a = OembedNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
