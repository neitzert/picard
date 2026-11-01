import asyncio, os
import pytest
from picard.adapters.trello_desc_adapter import TrelloDescAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TRELLO_DESC_TOKEN"),
    reason="TRELLO_DESC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TRELLO_DESC_TOKEN"), reason="TRELLO_DESC_TOKEN not set")


def test_trello_desc_round_trip():
    async def _run():
        a = TrelloDescAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "trello-desc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TRELLO_DESC_TOKEN"), reason="TRELLO_DESC_TOKEN not set")


def test_trello_desc_health():
    async def _run():
        a = TrelloDescAdapter()
        assert await a.health_check()
    asyncio.run(_run())
