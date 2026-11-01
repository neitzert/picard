import asyncio, os
import pytest
from picard.adapters.proagrica_note_adapter import ProagricaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PROAGRICA_TOKEN"),
    reason="PROAGRICA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PROAGRICA_TOKEN"), reason="PROAGRICA_TOKEN not set")


def test_proagrica_note_round_trip():
    async def _run():
        a = ProagricaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "proagrica-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PROAGRICA_TOKEN"), reason="PROAGRICA_TOKEN not set")


def test_proagrica_note_health():
    async def _run():
        a = ProagricaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
