import asyncio, os
import pytest
from picard.adapters.modbus_note_adapter import ModbusNoteAdapter
import os

pytestmark = pytest.mark.skip(reason="requires Linux kernel features")



@pytest.mark.skipif(not os.getenv("MODBUS_TOKEN"), reason="MODBUS_TOKEN not set")


def test_modbus_note_round_trip():
    async def _run():
        a = ModbusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "modbus-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MODBUS_TOKEN"), reason="MODBUS_TOKEN not set")


def test_modbus_note_health():
    async def _run():
        a = ModbusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
