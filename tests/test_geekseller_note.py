import asyncio, os
import pytest
from picard.adapters.geekseller_note_adapter import GeeksellerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GEEKSELLER_TOKEN"),
    reason="GEEKSELLER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GEEKSELLER_TOKEN"), reason="GEEKSELLER_TOKEN not set")


def test_geekseller_note_round_trip():
    async def _run():
        a = GeeksellerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "geekseller-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GEEKSELLER_TOKEN"), reason="GEEKSELLER_TOKEN not set")


def test_geekseller_note_health():
    async def _run():
        a = GeeksellerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
