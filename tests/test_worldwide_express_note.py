import asyncio, os
import pytest
from picard.adapters.worldwide_express_note_adapter import WorldwideExpressNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WORLDWIDE_EXPRESS_TOKEN"),
    reason="WORLDWIDE_EXPRESS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WORLDWIDE_EXPRESS_TOKEN"), reason="WORLDWIDE_EXPRESS_TOKEN not set")


def test_worldwide_express_note_round_trip():
    async def _run():
        a = WorldwideExpressNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "worldwide-express-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WORLDWIDE_EXPRESS_TOKEN"), reason="WORLDWIDE_EXPRESS_TOKEN not set")


def test_worldwide_express_note_health():
    async def _run():
        a = WorldwideExpressNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
