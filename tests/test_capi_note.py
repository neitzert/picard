import asyncio, os
import pytest
from picard.adapters.capi_note_adapter import CapiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CAPI_TOKEN"),
    reason="CAPI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CAPI_TOKEN"), reason="CAPI_TOKEN not set")


def test_capi_note_round_trip():
    async def _run():
        a = CapiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "capi-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CAPI_TOKEN"), reason="CAPI_TOKEN not set")


def test_capi_note_health():
    async def _run():
        a = CapiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
