import asyncio, os
import pytest
from picard.adapters.nsp_note_adapter import NspNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NSP_TOKEN"),
    reason="NSP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NSP_TOKEN"), reason="NSP_TOKEN not set")


def test_nsp_note_round_trip():
    async def _run():
        a = NspNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nsp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NSP_TOKEN"), reason="NSP_TOKEN not set")


def test_nsp_note_health():
    async def _run():
        a = NspNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
