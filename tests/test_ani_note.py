import asyncio, os
import pytest
from picard.adapters.ani_note_adapter import AniNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ANI_TOKEN"),
    reason="ANI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ANI_TOKEN"), reason="ANI_TOKEN not set")


def test_ani_note_round_trip():
    async def _run():
        a = AniNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ani-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ANI_TOKEN"), reason="ANI_TOKEN not set")


def test_ani_note_health():
    async def _run():
        a = AniNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
