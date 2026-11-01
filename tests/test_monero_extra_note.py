import asyncio, os
import pytest
from picard.adapters.monero_extra_note_adapter import MoneroExtraNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MONERO_EXTRA_TOKEN"),
    reason="MONERO_EXTRA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MONERO_EXTRA_TOKEN"), reason="MONERO_EXTRA_TOKEN not set")


def test_monero_extra_note_round_trip():
    async def _run():
        a = MoneroExtraNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "monero-extra-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MONERO_EXTRA_TOKEN"), reason="MONERO_EXTRA_TOKEN not set")


def test_monero_extra_note_health():
    async def _run():
        a = MoneroExtraNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
