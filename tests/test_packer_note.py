import asyncio, os
import pytest
from picard.adapters.packer_note_adapter import PackerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PACKER_TOKEN"),
    reason="PACKER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PACKER_TOKEN"), reason="PACKER_TOKEN not set")


def test_packer_note_round_trip():
    async def _run():
        a = PackerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "packer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PACKER_TOKEN"), reason="PACKER_TOKEN not set")


def test_packer_note_health():
    async def _run():
        a = PackerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
