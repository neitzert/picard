import asyncio, os
import pytest
from picard.adapters.cbor_web_token_note_adapter import CborWebTokenNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CBOR_WEB_TOKEN_TOKEN"),
    reason="CBOR_WEB_TOKEN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CBOR_WEB_TOKEN_TOKEN"), reason="CBOR_WEB_TOKEN_TOKEN not set")


def test_cbor_web_token_note_round_trip():
    async def _run():
        a = CborWebTokenNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cbor-web-token-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CBOR_WEB_TOKEN_TOKEN"), reason="CBOR_WEB_TOKEN_TOKEN not set")


def test_cbor_web_token_note_health():
    async def _run():
        a = CborWebTokenNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
