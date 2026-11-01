import asyncio, os
import pytest
from picard.adapters.sphera_note_adapter import SpheraNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPHERA_TOKEN"),
    reason="SPHERA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SPHERA_TOKEN"), reason="SPHERA_TOKEN not set")


def test_sphera_note_round_trip():
    async def _run():
        a = SpheraNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sphera-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SPHERA_TOKEN"), reason="SPHERA_TOKEN not set")


def test_sphera_note_health():
    async def _run():
        a = SpheraNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
