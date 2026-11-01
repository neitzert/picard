import asyncio, os
import pytest
from picard.adapters.azure_cdn_note_adapter import AzureCdnNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_CDN_TOKEN"),
    reason="AZURE_CDN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AZURE_CDN_TOKEN"), reason="AZURE_CDN_TOKEN not set")


def test_azure_cdn_note_round_trip():
    async def _run():
        a = AzureCdnNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-cdn-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AZURE_CDN_TOKEN"), reason="AZURE_CDN_TOKEN not set")


def test_azure_cdn_note_health():
    async def _run():
        a = AzureCdnNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
