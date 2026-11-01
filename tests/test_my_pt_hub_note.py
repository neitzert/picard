import asyncio, os
import pytest
from picard.adapters.my_pt_hub_note_adapter import MyPtHubNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MY_PT_HUB_TOKEN"),
    reason="MY_PT_HUB_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MY_PT_HUB_TOKEN"), reason="MY_PT_HUB_TOKEN not set")


def test_my_pt_hub_note_round_trip():
    async def _run():
        a = MyPtHubNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "my-pt-hub-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MY_PT_HUB_TOKEN"), reason="MY_PT_HUB_TOKEN not set")


def test_my_pt_hub_note_health():
    async def _run():
        a = MyPtHubNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
