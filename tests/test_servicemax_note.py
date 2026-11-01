import asyncio, os
import pytest
from picard.adapters.servicemax_note_adapter import ServicemaxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SERVICEMAX_TOKEN"),
    reason="SERVICEMAX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SERVICEMAX_TOKEN"), reason="SERVICEMAX_TOKEN not set")


def test_servicemax_note_round_trip():
    async def _run():
        a = ServicemaxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "servicemax-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SERVICEMAX_TOKEN"), reason="SERVICEMAX_TOKEN not set")


def test_servicemax_note_health():
    async def _run():
        a = ServicemaxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
