import asyncio, os
import pytest
from picard.adapters.chatra_note_adapter import ChatraNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHATRA_TOKEN"),
    reason="CHATRA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CHATRA_TOKEN"), reason="CHATRA_TOKEN not set")


def test_chatra_note_round_trip():
    async def _run():
        a = ChatraNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "chatra-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CHATRA_TOKEN"), reason="CHATRA_TOKEN not set")


def test_chatra_note_health():
    async def _run():
        a = ChatraNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
