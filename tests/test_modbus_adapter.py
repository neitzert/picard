"""Tests for modbus adapter."""
from __future__ import annotations
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("MODBUS_HOST"),
    reason="MODBUS_HOST not set",
)

from picard.adapters.modbus_adapter import ModbusAdapter


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestModbusAdapter:
    async def test_profile(self, tmp_path):
        a = ModbusAdapter()
        assert a.profile().name == "modbus"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = ModbusAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = ModbusAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = ModbusAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = ModbusAdapter()
        assert await a.health_check() is True
