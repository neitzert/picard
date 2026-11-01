import asyncio, os
import pytest
from picard.adapters.ecomdash_note_adapter import EcomdashNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ECOMDASH_TOKEN"),
    reason="ECOMDASH_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ECOMDASH_TOKEN"), reason="ECOMDASH_TOKEN not set")


def test_ecomdash_note_round_trip():
    async def _run():
        a = EcomdashNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ecomdash-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ECOMDASH_TOKEN"), reason="ECOMDASH_TOKEN not set")


def test_ecomdash_note_health():
    async def _run():
        a = EcomdashNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
