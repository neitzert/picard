import asyncio, os
import pytest
from picard.adapters.informatica_catalog_note_adapter import InformaticaCatalogNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INFORMATICA_CATALOG_TOKEN"),
    reason="INFORMATICA_CATALOG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("INFORMATICA_CATALOG_TOKEN"), reason="INFORMATICA_CATALOG_TOKEN not set")

def test_informatica_catalog_note_round_trip():
    async def _run():
        a = InformaticaCatalogNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "informatica-catalog-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("INFORMATICA_CATALOG_TOKEN"), reason="INFORMATICA_CATALOG_TOKEN not set")

def test_informatica_catalog_note_health():
    async def _run():
        a = InformaticaCatalogNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
