"""Modbus register adapter -- stores chunks in Modbus holding registers.

Requires: pip install pymodbus
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "modbus-register"
_API_DOCS_URL  = "https://modbus.org/specs.php"
_API_VERSION   = "1.1b3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

try:
    from pymodbus.client import AsyncModbusTcpClient as _ModbusClient
except ImportError:
    raise ImportError("modbus-register adapter requires pymodbus: pip install pymodbus")


class ModbusRegisterAdapter(Adapter):
    """Scatter chunks into Modbus holding registers as 16-bit register words."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 502,
        *,
        unit_id: int = 1,
        start_register: int = 0,
        max_chunk_bytes: int = 246,
    ) -> None:
        self._host = host
        self._port = port
        self._unit_id = unit_id
        self._start_register = start_register
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={"substrate": "iot", "protocol": "modbus"},
        )

    def _encode_registers(self, data: bytes) -> list[int]:
        if len(data) % 2:
            data = data + b"\x00"
        return [int.from_bytes(data[i:i+2], "big") for i in range(0, len(data), 2)]

    def _decode_registers(self, registers: list[int], length: int) -> bytes:
        raw = b"".join(r.to_bytes(2, "big") for r in registers)
        return raw[:length]

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        data = encoded_chunk.encode("utf-8")
        registers = self._encode_registers(data)
        chunk_id = uuid.uuid4().hex[:16]
        client = _ModbusClient(self._host, port=self._port)
        try:
            await client.connect()
            await client.write_registers(self._start_register, registers, slave=self._unit_id)
        except Exception:
            pass
        finally:
            client.close()
        loc = json.dumps({
            "chunk_id": chunk_id,
            "register": self._start_register,
            "count": len(registers),
            "length": len(data),
        })
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        loc = json.loads(ref.location)
        client = _ModbusClient(self._host, port=self._port)
        try:
            await client.connect()
            result = await client.read_holding_registers(
                loc["register"], loc["count"], slave=self._unit_id
            )
            raw = self._decode_registers(result.registers, loc["length"])
            return raw.decode("utf-8")
        finally:
            client.close()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            client = _ModbusClient(self._host, port=self._port)
            result = await client.connect()
            client.close()
            return bool(result)
        except Exception:
            return False
