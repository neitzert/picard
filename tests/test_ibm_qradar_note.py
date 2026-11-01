import asyncio, os
import pytest
from picard.adapters.ibm_qradar_note_adapter import IbmQradarNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IBM_QRADAR_TOKEN"),
    reason="IBM_QRADAR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IBM_QRADAR_TOKEN"), reason="IBM_QRADAR_TOKEN not set")


def test_ibm_qradar_note_round_trip():
    async def _run():
        a = IbmQradarNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ibm-qradar-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IBM_QRADAR_TOKEN"), reason="IBM_QRADAR_TOKEN not set")


def test_ibm_qradar_note_health():
    async def _run():
        a = IbmQradarNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
