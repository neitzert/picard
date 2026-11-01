import asyncio, os
import pytest
from picard.adapters.amanda_note_adapter import AmandaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AMANDA_TOKEN"),
    reason="AMANDA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AMANDA_TOKEN"), reason="AMANDA_TOKEN not set")


def test_amanda_note_round_trip():
    async def _run():
        a = AmandaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "amanda-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AMANDA_TOKEN"), reason="AMANDA_TOKEN not set")


def test_amanda_note_health():
    async def _run():
        a = AmandaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
