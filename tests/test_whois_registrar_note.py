import asyncio, os
import pytest
from picard.adapters.whois_registrar_note_adapter import WhoisRegistrarNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WHOIS_SERVER"),
    reason="WHOIS_SERVER not set",
)



@pytest.mark.skipif(not os.getenv("WHOIS_REGISTRAR_TOKEN"), reason="WHOIS_REGISTRAR_TOKEN not set")


def test_whois_registrar_note_round_trip():
    async def _run():
        a = WhoisRegistrarNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "whois-registrar-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WHOIS_REGISTRAR_TOKEN"), reason="WHOIS_REGISTRAR_TOKEN not set")


def test_whois_registrar_note_health():
    async def _run():
        a = WhoisRegistrarNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
