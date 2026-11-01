import asyncio, os
import pytest
from picard.adapters.pivot_bio_note_adapter import PivotBioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PIVOT_BIO_TOKEN"),
    reason="PIVOT_BIO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PIVOT_BIO_TOKEN"), reason="PIVOT_BIO_TOKEN not set")

def test_pivot_bio_note_round_trip():
    async def _run():
        a = PivotBioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pivot-bio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PIVOT_BIO_TOKEN"), reason="PIVOT_BIO_TOKEN not set")

def test_pivot_bio_note_health():
    async def _run():
        a = PivotBioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
