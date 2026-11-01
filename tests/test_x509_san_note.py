import asyncio, os
import pytest
from picard.adapters.x509_san_note_adapter import X509SanNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("X509_SAN_TOKEN"),
    reason="X509_SAN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("X509_SAN_TOKEN"), reason="X509_SAN_TOKEN not set")


def test_x509_san_note_round_trip():
    async def _run():
        a = X509SanNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "x509-san-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("X509_SAN_TOKEN"), reason="X509_SAN_TOKEN not set")


def test_x509_san_note_health():
    async def _run():
        a = X509SanNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
