import asyncio, os
import pytest
from picard.adapters.rsa_archer_note_adapter import RsaArcherNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RSA_ARCHER_TOKEN"),
    reason="RSA_ARCHER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("RSA_ARCHER_TOKEN"), reason="RSA_ARCHER_TOKEN not set")


def test_rsa_archer_note_round_trip():
    async def _run():
        a = RsaArcherNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rsa-archer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("RSA_ARCHER_TOKEN"), reason="RSA_ARCHER_TOKEN not set")


def test_rsa_archer_note_health():
    async def _run():
        a = RsaArcherNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
