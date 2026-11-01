import asyncio, os
import pytest
from picard.adapters.lvm_note_adapter import LvmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LVM_VG"),
    reason="LVM_VG not set",
)


@pytest.mark.skipif(not os.getenv("LVM_TOKEN"), reason="LVM_TOKEN not set")

def test_lvm_note_round_trip():
    async def _run():
        a = LvmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lvm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LVM_TOKEN"), reason="LVM_TOKEN not set")

def test_lvm_note_health():
    async def _run():
        a = LvmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
