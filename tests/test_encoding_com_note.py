import asyncio, os
import pytest
from picard.adapters.encoding_com_note_adapter import EncodingComNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ENCODING_COM_TOKEN"),
    reason="ENCODING_COM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ENCODING_COM_TOKEN"), reason="ENCODING_COM_TOKEN not set")


def test_encoding_com_note_round_trip():
    async def _run():
        a = EncodingComNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "encoding-com-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ENCODING_COM_TOKEN"), reason="ENCODING_COM_TOKEN not set")


def test_encoding_com_note_health():
    async def _run():
        a = EncodingComNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
