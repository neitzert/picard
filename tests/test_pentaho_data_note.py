import asyncio, os
import pytest
from picard.adapters.pentaho_data_note_adapter import PentahoDataNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PENTAHO_DATA_TOKEN"),
    reason="PENTAHO_DATA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PENTAHO_DATA_TOKEN"), reason="PENTAHO_DATA_TOKEN not set")


def test_pentaho_data_note_round_trip():
    async def _run():
        a = PentahoDataNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pentaho-data-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PENTAHO_DATA_TOKEN"), reason="PENTAHO_DATA_TOKEN not set")


def test_pentaho_data_note_health():
    async def _run():
        a = PentahoDataNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
