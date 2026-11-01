import asyncio, os
import pytest, pytest
from picard.adapters.cozy_note_adapter import CozyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COZY_TOKEN"),
    reason="COZY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COZY_TOKEN"), reason="COZY_TOKEN not set")


def test_cozy_note_round_trip():
    async def _run():
        a = CozyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cozy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COZY_TOKEN"), reason="COZY_TOKEN not set")


def test_cozy_note_health():
    async def _run():
        a = CozyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COZY_TOKEN"), reason="COZY_TOKEN not set")


def test_cozy_note_list():
    async def _run():
        a = CozyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "cozy-note" for r in chunks)
    asyncio.run(_run())
