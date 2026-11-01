import asyncio, os
import pytest
from picard.adapters.yooz_note_adapter import YoozNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("YOOZ_TOKEN"),
    reason="YOOZ_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("YOOZ_TOKEN"), reason="YOOZ_TOKEN not set")

def test_yooz_note_round_trip():
    async def _run():
        a = YoozNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "yooz-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("YOOZ_TOKEN"), reason="YOOZ_TOKEN not set")

def test_yooz_note_health():
    async def _run():
        a = YoozNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
