import asyncio, os
import pytest
from picard.adapters.pak_description_adapter import PakDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAK_TOKEN"),
    reason="PAK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PAK_TOKEN"), reason="PAK_TOKEN not set")


def test_pak_description_round_trip():
    async def _run():
        a = PakDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pak-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PAK_TOKEN"), reason="PAK_TOKEN not set")


def test_pak_description_health():
    async def _run():
        a = PakDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
