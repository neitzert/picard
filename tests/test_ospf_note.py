import asyncio, os
import pytest
from picard.adapters.ospf_note_adapter import OspfNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OSPF_INTERFACE"),
    reason="OSPF_INTERFACE not set",
)



@pytest.mark.skipif(not os.getenv("OSPF_TOKEN"), reason="OSPF_TOKEN not set")


def test_ospf_note_round_trip():
    async def _run():
        a = OspfNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ospf-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OSPF_TOKEN"), reason="OSPF_TOKEN not set")


def test_ospf_note_health():
    async def _run():
        a = OspfNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
