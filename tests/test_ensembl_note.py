import asyncio, os
import pytest
from picard.adapters.ensembl_note_adapter import EnsemblNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ENSEMBL_TOKEN"),
    reason="ENSEMBL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ENSEMBL_TOKEN"), reason="ENSEMBL_TOKEN not set")


def test_ensembl_note_round_trip():
    async def _run():
        a = EnsemblNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ensembl-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ENSEMBL_TOKEN"), reason="ENSEMBL_TOKEN not set")


def test_ensembl_note_health():
    async def _run():
        a = EnsemblNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
