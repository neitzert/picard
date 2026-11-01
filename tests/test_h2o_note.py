import asyncio, os
import pytest
from picard.adapters.h2o_note_adapter import H2oNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("H2O_TOKEN"),
    reason="H2O_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("H2O_TOKEN"), reason="H2O_TOKEN not set")


def test_h2o_note_round_trip():
    async def _run():
        a = H2oNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "h2o-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("H2O_TOKEN"), reason="H2O_TOKEN not set")


def test_h2o_note_health():
    async def _run():
        a = H2oNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
