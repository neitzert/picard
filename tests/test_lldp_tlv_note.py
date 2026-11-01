import asyncio, os
import pytest
from picard.adapters.lldp_tlv_note_adapter import LldpTlvNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LLDP_TLV_TOKEN"),
    reason="LLDP_TLV_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LLDP_TLV_TOKEN"), reason="LLDP_TLV_TOKEN not set")

def test_lldp_tlv_note_round_trip():
    async def _run():
        a = LldpTlvNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lldp-tlv-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LLDP_TLV_TOKEN"), reason="LLDP_TLV_TOKEN not set")

def test_lldp_tlv_note_health():
    async def _run():
        a = LldpTlvNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
