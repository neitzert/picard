import asyncio, os
import pytest
from picard.adapters.algorand_note_field_adapter import AlgorandNoteFieldAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ALGORAND_FIELD_TOKEN"),
    reason="ALGORAND_FIELD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ALGORAND_FIELD_TOKEN"), reason="ALGORAND_FIELD_TOKEN not set")


def test_algorand_note_field_round_trip():
    async def _run():
        a = AlgorandNoteFieldAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "algorand-note-field"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ALGORAND_FIELD_TOKEN"), reason="ALGORAND_FIELD_TOKEN not set")


def test_algorand_note_field_health():
    async def _run():
        a = AlgorandNoteFieldAdapter()
        assert await a.health_check()
    asyncio.run(_run())
