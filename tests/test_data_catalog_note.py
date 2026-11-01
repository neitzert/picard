import asyncio, os
import pytest
from picard.adapters.data_catalog_note_adapter import DataCatalogNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DATA_CATALOG_TOKEN"),
    reason="DATA_CATALOG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DATA_CATALOG_TOKEN"), reason="DATA_CATALOG_TOKEN not set")

def test_data_catalog_note_round_trip():
    async def _run():
        a = DataCatalogNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "data-catalog-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DATA_CATALOG_TOKEN"), reason="DATA_CATALOG_TOKEN not set")

def test_data_catalog_note_health():
    async def _run():
        a = DataCatalogNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
