import asyncio, os
import pytest
from picard.adapters.toast_pos_note_adapter import ToastPosNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOAST_POS_TOKEN"),
    reason="TOAST_POS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TOAST_POS_TOKEN"), reason="TOAST_POS_TOKEN not set")


def test_toast_pos_note_round_trip():
    async def _run():
        a = ToastPosNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "toast-pos-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TOAST_POS_TOKEN"), reason="TOAST_POS_TOKEN not set")


def test_toast_pos_note_health():
    async def _run():
        a = ToastPosNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
