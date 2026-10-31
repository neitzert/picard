"""Tests for the Modbus register adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("MODBUS_HOST"), reason="MODBUS_HOST not set")


def test_import_requires_pymodbus(monkeypatch):
    import sys
    for mod in list(sys.modules.keys()):
        if mod.startswith("pymodbus"):
            monkeypatch.setitem(sys.modules, mod, None)
    monkeypatch.setitem(sys.modules, "pymodbus", None)
    if "picard.adapters.modbus_register_adapter" in sys.modules:
        del sys.modules["picard.adapters.modbus_register_adapter"]
    with pytest.raises((ImportError, SystemError)):
        import picard.adapters.modbus_register_adapter


def test_import_succeeds():
    pytest.importorskip("pymodbus")
    from picard.adapters.modbus_register_adapter import ModbusRegisterAdapter
    assert ModbusRegisterAdapter().profile().name == "modbus-register"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.modbus_register_adapter import ModbusRegisterAdapter
    from picard.chunker import Chunk
    a = ModbusRegisterAdapter(
        host=os.environ["MODBUS_HOST"],
        port=int(os.environ.get("MODBUS_PORT", "502")),
    )
    enc = Chunk(version=1, manifest_id="live", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
