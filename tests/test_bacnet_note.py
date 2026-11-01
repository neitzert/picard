import asyncio, os
import pytest
from picard.adapters.bacnet_note_adapter import BacnetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BACNET_HOST"),
    reason="BACNET_HOST not set",
)



@pytest.mark.skipif(not os.getenv("BACNET_TOKEN"), reason="BACNET_TOKEN not set")


def test_bacnet_note_round_trip():
    async def _run():
        a = BacnetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bacnet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BACNET_TOKEN"), reason="BACNET_TOKEN not set")


def test_bacnet_note_health():
    async def _run():
        a = BacnetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
