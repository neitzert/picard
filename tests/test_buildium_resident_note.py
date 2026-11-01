import asyncio, os
import pytest, pytest
from picard.adapters.buildium_resident_note_adapter import BuildiumResidentNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BUILDIUM_RESIDENT_TOKEN"),
    reason="BUILDIUM_RESIDENT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BUILDIUM_RESIDENT_TOKEN"), reason="BUILDIUM_RESIDENT_TOKEN not set")


def test_buildium_resident_note_round_trip():
    async def _run():
        a = BuildiumResidentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "buildium-resident-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BUILDIUM_RESIDENT_TOKEN"), reason="BUILDIUM_RESIDENT_TOKEN not set")


def test_buildium_resident_note_health():
    async def _run():
        a = BuildiumResidentNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BUILDIUM_RESIDENT_TOKEN"), reason="BUILDIUM_RESIDENT_TOKEN not set")


def test_buildium_resident_note_list():
    async def _run():
        a = BuildiumResidentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "buildium-resident-note" for r in chunks)
    asyncio.run(_run())
