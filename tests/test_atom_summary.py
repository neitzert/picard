import asyncio, os
import pytest
from picard.adapters.atom_summary_adapter import AtomSummaryAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ATOM_SUMMARY_TOKEN"),
    reason="ATOM_SUMMARY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ATOM_SUMMARY_TOKEN"), reason="ATOM_SUMMARY_TOKEN not set")


def test_atom_summary_round_trip():
    async def _run():
        a = AtomSummaryAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "atom-summary"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ATOM_SUMMARY_TOKEN"), reason="ATOM_SUMMARY_TOKEN not set")


def test_atom_summary_health():
    async def _run():
        a = AtomSummaryAdapter()
        assert await a.health_check()
    asyncio.run(_run())
