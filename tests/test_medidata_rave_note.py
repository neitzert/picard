import asyncio, os
import pytest
from picard.adapters.medidata_rave_note_adapter import MedidataRaveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MEDIDATA_RAVE_TOKEN"),
    reason="MEDIDATA_RAVE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MEDIDATA_RAVE_TOKEN"), reason="MEDIDATA_RAVE_TOKEN not set")


def test_medidata_rave_note_round_trip():
    async def _run():
        a = MedidataRaveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "medidata-rave-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MEDIDATA_RAVE_TOKEN"), reason="MEDIDATA_RAVE_TOKEN not set")


def test_medidata_rave_note_health():
    async def _run():
        a = MedidataRaveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
