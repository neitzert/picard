import asyncio, os
import pytest
from picard.adapters.qoi_note_adapter import QoiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("QOI_TOKEN"),
    reason="QOI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("QOI_TOKEN"), reason="QOI_TOKEN not set")


def test_qoi_note_round_trip():
    async def _run():
        a = QoiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "qoi-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("QOI_TOKEN"), reason="QOI_TOKEN not set")


def test_qoi_note_health():
    async def _run():
        a = QoiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
