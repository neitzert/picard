import asyncio, os
import pytest
from picard.adapters.dentrixnote_adapter import DentrixnoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DENTRIXNOTE_TOKEN"),
    reason="DENTRIXNOTE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DENTRIXNOTE_TOKEN"), reason="DENTRIXNOTE_TOKEN not set")


def test_dentrixnote_round_trip():
    async def _run():
        a = DentrixnoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dentrixnote"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DENTRIXNOTE_TOKEN"), reason="DENTRIXNOTE_TOKEN not set")


def test_dentrixnote_health():
    async def _run():
        a = DentrixnoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
