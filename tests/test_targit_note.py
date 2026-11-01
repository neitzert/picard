import asyncio, os
import pytest, pytest
from picard.adapters.targit_note_adapter import TargitNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TARGIT_TOKEN"),
    reason="TARGIT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TARGIT_TOKEN"), reason="TARGIT_TOKEN not set")


def test_targit_note_round_trip():
    async def _run():
        a = TargitNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "targit-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TARGIT_TOKEN"), reason="TARGIT_TOKEN not set")


def test_targit_note_health():
    async def _run():
        a = TargitNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TARGIT_TOKEN"), reason="TARGIT_TOKEN not set")


def test_targit_note_list():
    async def _run():
        a = TargitNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "targit-note" for r in chunks)
    asyncio.run(_run())
