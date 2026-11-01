import asyncio, os
import pytest
from picard.adapters.silverware_note_adapter import SilverwareNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SILVERWARE_TOKEN"),
    reason="SILVERWARE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SILVERWARE_TOKEN"), reason="SILVERWARE_TOKEN not set")


def test_silverware_note_round_trip():
    async def _run():
        a = SilverwareNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "silverware-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SILVERWARE_TOKEN"), reason="SILVERWARE_TOKEN not set")


def test_silverware_note_health():
    async def _run():
        a = SilverwareNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
