import asyncio, os
import pytest
from picard.adapters.dexis_note_adapter import DexisNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DEXIS_TOKEN"),
    reason="DEXIS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DEXIS_TOKEN"), reason="DEXIS_TOKEN not set")


def test_dexis_note_round_trip():
    async def _run():
        a = DexisNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dexis-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DEXIS_TOKEN"), reason="DEXIS_TOKEN not set")


def test_dexis_note_health():
    async def _run():
        a = DexisNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
