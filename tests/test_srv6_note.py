import asyncio, os
import pytest
from picard.adapters.srv6_note_adapter import Srv6NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SRV6_TOKEN"),
    reason="SRV6_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SRV6_TOKEN"), reason="SRV6_TOKEN not set")


def test_srv6_note_round_trip():
    async def _run():
        a = Srv6NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "srv6-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SRV6_TOKEN"), reason="SRV6_TOKEN not set")


def test_srv6_note_health():
    async def _run():
        a = Srv6NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
