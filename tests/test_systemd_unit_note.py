import asyncio, os
import pytest
from picard.adapters.systemd_unit_note_adapter import SystemdUnitNoteAdapter
import os

pytestmark = pytest.mark.skip(reason="requires Linux kernel features")


@pytest.mark.skipif(not os.getenv("SYSTEMD_UNIT_TOKEN"), reason="SYSTEMD_UNIT_TOKEN not set")

def test_systemd_unit_note_round_trip():
    async def _run():
        a = SystemdUnitNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "systemd-unit-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SYSTEMD_UNIT_TOKEN"), reason="SYSTEMD_UNIT_TOKEN not set")

def test_systemd_unit_note_health():
    async def _run():
        a = SystemdUnitNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
