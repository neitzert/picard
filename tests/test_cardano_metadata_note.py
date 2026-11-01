import asyncio, os
import pytest
from picard.adapters.cardano_metadata_note_adapter import CardanoMetadataNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CARDANO_METADATA_TOKEN"),
    reason="CARDANO_METADATA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CARDANO_METADATA_TOKEN"), reason="CARDANO_METADATA_TOKEN not set")


def test_cardano_metadata_note_round_trip():
    async def _run():
        a = CardanoMetadataNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cardano-metadata-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CARDANO_METADATA_TOKEN"), reason="CARDANO_METADATA_TOKEN not set")


def test_cardano_metadata_note_health():
    async def _run():
        a = CardanoMetadataNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
