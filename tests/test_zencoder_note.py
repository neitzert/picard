import asyncio, os
import pytest
from picard.adapters.zencoder_note_adapter import ZencoderNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZENCODER_TOKEN"),
    reason="ZENCODER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ZENCODER_TOKEN"), reason="ZENCODER_TOKEN not set")


def test_zencoder_note_round_trip():
    async def _run():
        a = ZencoderNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zencoder-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZENCODER_TOKEN"), reason="ZENCODER_TOKEN not set")


def test_zencoder_note_health():
    async def _run():
        a = ZencoderNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
