import asyncio, os
import pytest
from picard.adapters.asn1_note_adapter import Asn1NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ASN1_TOKEN"),
    reason="ASN1_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ASN1_TOKEN"), reason="ASN1_TOKEN not set")


def test_asn1_note_round_trip():
    async def _run():
        a = Asn1NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "asn1-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ASN1_TOKEN"), reason="ASN1_TOKEN not set")


def test_asn1_note_health():
    async def _run():
        a = Asn1NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
