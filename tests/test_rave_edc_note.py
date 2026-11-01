import asyncio, os
import pytest
from picard.adapters.rave_edc_note_adapter import RaveEdcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RAVE_EDC_TOKEN"),
    reason="RAVE_EDC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("RAVE_EDC_TOKEN"), reason="RAVE_EDC_TOKEN not set")


def test_rave_edc_note_round_trip():
    async def _run():
        a = RaveEdcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rave-edc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("RAVE_EDC_TOKEN"), reason="RAVE_EDC_TOKEN not set")


def test_rave_edc_note_health():
    async def _run():
        a = RaveEdcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
