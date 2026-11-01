import asyncio, os
import pytest
from picard.adapters.e_builder_note_adapter import EBuilderNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("E_BUILDER_TOKEN"),
    reason="E_BUILDER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("E_BUILDER_TOKEN"), reason="E_BUILDER_TOKEN not set")


def test_e_builder_note_round_trip():
    async def _run():
        a = EBuilderNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "e-builder-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("E_BUILDER_TOKEN"), reason="E_BUILDER_TOKEN not set")


def test_e_builder_note_health():
    async def _run():
        a = EBuilderNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
