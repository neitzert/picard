import asyncio, os
import pytest
from picard.adapters.pkcs12_note_adapter import Pkcs12NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PKCS12_TOKEN"),
    reason="PKCS12_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PKCS12_TOKEN"), reason="PKCS12_TOKEN not set")


def test_pkcs12_note_round_trip():
    async def _run():
        a = Pkcs12NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pkcs12-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PKCS12_TOKEN"), reason="PKCS12_TOKEN not set")


def test_pkcs12_note_health():
    async def _run():
        a = Pkcs12NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
