import asyncio, os
import pytest
from picard.adapters.asf_note_adapter import AsfNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ASF_TOKEN"),
    reason="ASF_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ASF_TOKEN"), reason="ASF_TOKEN not set")


def test_asf_note_round_trip():
    async def _run():
        a = AsfNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "asf-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ASF_TOKEN"), reason="ASF_TOKEN not set")


def test_asf_note_health():
    async def _run():
        a = AsfNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
