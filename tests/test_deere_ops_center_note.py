import asyncio, os
import pytest
from picard.adapters.deere_ops_center_note_adapter import DeereOpsCenterNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DEERE_OPS_CENTER_TOKEN"),
    reason="DEERE_OPS_CENTER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DEERE_OPS_CENTER_TOKEN"), reason="DEERE_OPS_CENTER_TOKEN not set")


def test_deere_ops_center_note_round_trip():
    async def _run():
        a = DeereOpsCenterNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "deere-ops-center-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DEERE_OPS_CENTER_TOKEN"), reason="DEERE_OPS_CENTER_TOKEN not set")


def test_deere_ops_center_note_health():
    async def _run():
        a = DeereOpsCenterNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
