import asyncio, os
import pytest
from picard.adapters.airbyte_note_adapter import AirbyteNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AIRBYTE_TOKEN"),
    reason="AIRBYTE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AIRBYTE_TOKEN"), reason="AIRBYTE_TOKEN not set")


def test_airbyte_note_round_trip():
    async def _run():
        a = AirbyteNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "airbyte-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AIRBYTE_TOKEN"), reason="AIRBYTE_TOKEN not set")


def test_airbyte_note_health():
    async def _run():
        a = AirbyteNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
