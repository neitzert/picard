import asyncio, os
import pytest
from picard.adapters.arweave_data_note_adapter import ArweaveDataNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ARWEAVE_DATA_TOKEN"),
    reason="ARWEAVE_DATA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ARWEAVE_DATA_TOKEN"), reason="ARWEAVE_DATA_TOKEN not set")


def test_arweave_data_note_round_trip():
    async def _run():
        a = ArweaveDataNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "arweave-data-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ARWEAVE_DATA_TOKEN"), reason="ARWEAVE_DATA_TOKEN not set")


def test_arweave_data_note_health():
    async def _run():
        a = ArweaveDataNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
