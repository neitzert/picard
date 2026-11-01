import asyncio, os
import pytest
from picard.adapters.cylance_note_adapter import CylanceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CYLANCE_TOKEN"),
    reason="CYLANCE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CYLANCE_TOKEN"), reason="CYLANCE_TOKEN not set")


def test_cylance_note_round_trip():
    async def _run():
        a = CylanceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cylance-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CYLANCE_TOKEN"), reason="CYLANCE_TOKEN not set")


def test_cylance_note_health():
    async def _run():
        a = CylanceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
