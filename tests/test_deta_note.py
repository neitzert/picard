import asyncio, os
import pytest
from picard.adapters.deta_note_adapter import DetaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DETA_TOKEN"),
    reason="DETA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DETA_TOKEN"), reason="DETA_TOKEN not set")


def test_deta_note_round_trip():
    async def _run():
        a = DetaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "deta-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DETA_TOKEN"), reason="DETA_TOKEN not set")


def test_deta_note_health():
    async def _run():
        a = DetaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
