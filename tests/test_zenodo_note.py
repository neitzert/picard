import asyncio, os
import pytest
from picard.adapters.zenodo_note_adapter import ZenodoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZENODO_TOKEN"),
    reason="ZENODO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ZENODO_TOKEN"), reason="ZENODO_TOKEN not set")


def test_zenodo_note_round_trip():
    async def _run():
        a = ZenodoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zenodo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZENODO_TOKEN"), reason="ZENODO_TOKEN not set")


def test_zenodo_note_health():
    async def _run():
        a = ZenodoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
