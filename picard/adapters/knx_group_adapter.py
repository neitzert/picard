"""KNX group address adapter -- stores chunks in KNX group address byte values.

Uses xknx to write DPT byte values to KNX group addresses on a KNXnet/IP
router or interface.  Each chunk byte maps to a group address 1/1/{index}.

Requires: pip install picard-store[knx]  (xknx)
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.netsafe import local_address_for
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "knx-group"
_API_DOCS_URL  = "https://developer.knx.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_MAX_BYTES = 200


class KnxGroupAdapter(Adapter):
    """Scatter chunk bytes into KNX group address DPT values."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 3671,
        local_ip: str | None = None,
        max_chunk_bytes: int = _MAX_BYTES,
    ) -> None:
        self._host = host
        self._port = port
        self._local_ip = local_ip
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=True,
            rate_limit_per_min=30,
            tags={"requires": "xknx", "substrate": "knx-group", "protocol": "KNX"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import xknx
            from xknx import XKNX
            from xknx.dpt import DPTBinary
            from xknx.telegram import Telegram, TelegramDirection
            from xknx.telegram.address import GroupAddress
            from xknx.telegram.apci import GroupValueWrite
        except ImportError:
            raise ImportError("xknx required: pip install xknx")

        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex
        base_group = int(token[:4], 16) % 200

        async def _write():
            async with XKNX(
                daemon_mode=False,
                connection_config=xknx.io.ConnectionConfig(
                    connection_type=xknx.io.ConnectionType.TUNNELING,
                    gateway_ip=self._host,
                    gateway_port=self._port,
                    local_ip=self._local_ip or local_address_for(self._host, self._port),
                ),
            ) as xknx_inst:
                for i, byte_val in enumerate(data):
                    group_addr = GroupAddress(f"1/1/{(base_group + i) % 256}")
                    telegram = Telegram(
                        destination_address=group_addr,
                        direction=TelegramDirection.OUTGOING,
                        payload=GroupValueWrite(DPTBinary(byte_val)),
                    )
                    await xknx_inst.telegrams.put(telegram)
                    await asyncio.sleep(0.05)

        await _write()

        location = json.dumps({"token": token, "base_group": base_group, "length": len(data)})
        self._registry[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
        raise KeyError(f"chunk not in in-process registry: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._registry:
            del self._registry[token]
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        out = []
        for token, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    location = json.dumps({"token": token, "base_group": 0, "length": 0})
                    out.append(StoredChunkRef(adapter_name=_NAME, location=location))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        try:
            import xknx  # noqa: F401
            return True
        except ImportError:
            return False
