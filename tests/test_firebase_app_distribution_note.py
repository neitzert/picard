import asyncio, os
import pytest
from picard.adapters.firebase_app_distribution_note_adapter import FirebaseAppDistributionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIREBASE_APP_DISTRIBUTION_TOKEN"),
    reason="FIREBASE_APP_DISTRIBUTION_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FIREBASE_APP_DISTRIBUTION_TOKEN"), reason="FIREBASE_APP_DISTRIBUTION_TOKEN not set")

def test_firebase_app_distribution_note_round_trip():
    async def _run():
        a = FirebaseAppDistributionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "firebase-app-distribution-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FIREBASE_APP_DISTRIBUTION_TOKEN"), reason="FIREBASE_APP_DISTRIBUTION_TOKEN not set")

def test_firebase_app_distribution_note_health():
    async def _run():
        a = FirebaseAppDistributionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
