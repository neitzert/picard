import asyncio, os
import pytest
from picard.adapters.mulesoft_api_note_adapter import MulesoftApiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MULESOFT_API_TOKEN"),
    reason="MULESOFT_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MULESOFT_API_TOKEN"), reason="MULESOFT_API_TOKEN not set")


def test_mulesoft_api_note_round_trip():
    async def _run():
        a = MulesoftApiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mulesoft-api-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MULESOFT_API_TOKEN"), reason="MULESOFT_API_TOKEN not set")


def test_mulesoft_api_note_health():
    async def _run():
        a = MulesoftApiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
