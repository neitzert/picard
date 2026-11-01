import asyncio, os
import pytest
from picard.adapters.kaa_note_adapter import KaaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KAA_TOKEN"),
    reason="KAA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KAA_TOKEN"), reason="KAA_TOKEN not set")


def test_kaa_note_round_trip():
    async def _run():
        a = KaaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kaa-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KAA_TOKEN"), reason="KAA_TOKEN not set")


def test_kaa_note_health():
    async def _run():
        a = KaaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
