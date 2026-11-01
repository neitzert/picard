import asyncio, os
import pytest
from picard.adapters.ktx_note_adapter import KtxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KTX_TOKEN"),
    reason="KTX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KTX_TOKEN"), reason="KTX_TOKEN not set")


def test_ktx_note_round_trip():
    async def _run():
        a = KtxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ktx-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KTX_TOKEN"), reason="KTX_TOKEN not set")


def test_ktx_note_health():
    async def _run():
        a = KtxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
