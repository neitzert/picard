import asyncio, os
import pytest
from picard.adapters.etc2_note_adapter import Etc2NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ETC2_TOKEN"),
    reason="ETC2_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ETC2_TOKEN"), reason="ETC2_TOKEN not set")


def test_etc2_note_round_trip():
    async def _run():
        a = Etc2NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "etc2-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ETC2_TOKEN"), reason="ETC2_TOKEN not set")


def test_etc2_note_health():
    async def _run():
        a = Etc2NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
