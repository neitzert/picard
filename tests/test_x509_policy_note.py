import asyncio, os
import pytest
from picard.adapters.x509_policy_note_adapter import X509PolicyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("X509_POLICY_TOKEN"),
    reason="X509_POLICY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("X509_POLICY_TOKEN"), reason="X509_POLICY_TOKEN not set")


def test_x509_policy_note_round_trip():
    async def _run():
        a = X509PolicyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "x509-policy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("X509_POLICY_TOKEN"), reason="X509_POLICY_TOKEN not set")


def test_x509_policy_note_health():
    async def _run():
        a = X509PolicyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
