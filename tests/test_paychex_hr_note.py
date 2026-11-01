import asyncio, os
import pytest
from picard.adapters.paychex_hr_note_adapter import PaychexHrNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAYCHEX_HR_TOKEN"),
    reason="PAYCHEX_HR_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PAYCHEX_HR_TOKEN"), reason="PAYCHEX_HR_TOKEN not set")

def test_paychex_hr_note_round_trip():
    async def _run():
        a = PaychexHrNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "paychex-hr-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PAYCHEX_HR_TOKEN"), reason="PAYCHEX_HR_TOKEN not set")

def test_paychex_hr_note_health():
    async def _run():
        a = PaychexHrNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
