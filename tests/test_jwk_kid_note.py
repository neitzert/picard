import asyncio, os
import pytest
from picard.adapters.jwk_kid_note_adapter import JwkKidNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JWK_KID_TOKEN"),
    reason="JWK_KID_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JWK_KID_TOKEN"), reason="JWK_KID_TOKEN not set")


def test_jwk_kid_note_round_trip():
    async def _run():
        a = JwkKidNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "jwk-kid-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JWK_KID_TOKEN"), reason="JWK_KID_TOKEN not set")


def test_jwk_kid_note_health():
    async def _run():
        a = JwkKidNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
