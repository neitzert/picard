import asyncio, os
import pytest
from picard.adapters.bmc_helix_note_adapter import BmcHelixNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BMC_HELIX_TOKEN"),
    reason="BMC_HELIX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BMC_HELIX_TOKEN"), reason="BMC_HELIX_TOKEN not set")


def test_bmc_helix_note_round_trip():
    async def _run():
        a = BmcHelixNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bmc-helix-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BMC_HELIX_TOKEN"), reason="BMC_HELIX_TOKEN not set")


def test_bmc_helix_note_health():
    async def _run():
        a = BmcHelixNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
