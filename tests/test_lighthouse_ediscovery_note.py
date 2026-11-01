import asyncio, os
import pytest
from picard.adapters.lighthouse_ediscovery_note_adapter import LighthouseEdiscoveryNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LIGHTHOUSE_EDISCOVERY_TOKEN"),
    reason="LIGHTHOUSE_EDISCOVERY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LIGHTHOUSE_EDISCOVERY_TOKEN"), reason="LIGHTHOUSE_EDISCOVERY_TOKEN not set")


def test_lighthouse_ediscovery_note_round_trip():
    async def _run():
        a = LighthouseEdiscoveryNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lighthouse-ediscovery-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LIGHTHOUSE_EDISCOVERY_TOKEN"), reason="LIGHTHOUSE_EDISCOVERY_TOKEN not set")


def test_lighthouse_ediscovery_note_health():
    async def _run():
        a = LighthouseEdiscoveryNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
