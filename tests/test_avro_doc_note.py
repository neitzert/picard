import asyncio, os
import pytest
from picard.adapters.avro_doc_note_adapter import AvroDocNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AVRO_DOC_TOKEN"),
    reason="AVRO_DOC_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AVRO_DOC_TOKEN"), reason="AVRO_DOC_TOKEN not set")

def test_avro_doc_note_round_trip():
    async def _run():
        a = AvroDocNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "avro-doc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AVRO_DOC_TOKEN"), reason="AVRO_DOC_TOKEN not set")

def test_avro_doc_note_health():
    async def _run():
        a = AvroDocNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
