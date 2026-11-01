import asyncio, os
import pytest
from picard.adapters.beyond_trust_note_adapter import BeyondTrustNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BEYOND_TRUST_TOKEN"),
    reason="BEYOND_TRUST_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BEYOND_TRUST_TOKEN"), reason="BEYOND_TRUST_TOKEN not set")


def test_beyond_trust_note_round_trip():
    async def _run():
        a = BeyondTrustNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "beyond-trust-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BEYOND_TRUST_TOKEN"), reason="BEYOND_TRUST_TOKEN not set")


def test_beyond_trust_note_health():
    async def _run():
        a = BeyondTrustNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
