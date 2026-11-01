import asyncio, os
import pytest
from picard.adapters.ospf_lsa_note_adapter import OspfLsaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OSPF_INTERFACE"),
    reason="OSPF_INTERFACE not set",
)


@pytest.mark.skipif(not os.getenv("OSPF_LSA_TOKEN"), reason="OSPF_LSA_TOKEN not set")

def test_ospf_lsa_note_round_trip():
    async def _run():
        a = OspfLsaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ospf-lsa-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("OSPF_LSA_TOKEN"), reason="OSPF_LSA_TOKEN not set")

def test_ospf_lsa_note_health():
    async def _run():
        a = OspfLsaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
