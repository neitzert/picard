import asyncio, os
import pytest
from picard.adapters.salesforce_mc_note_adapter import SalesforceMcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SALESFORCE_MC_TOKEN"),
    reason="SALESFORCE_MC_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SALESFORCE_MC_TOKEN"), reason="SALESFORCE_MC_TOKEN not set")

def test_salesforce_mc_note_round_trip():
    async def _run():
        a = SalesforceMcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "salesforce-mc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SALESFORCE_MC_TOKEN"), reason="SALESFORCE_MC_TOKEN not set")

def test_salesforce_mc_note_health():
    async def _run():
        a = SalesforceMcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
