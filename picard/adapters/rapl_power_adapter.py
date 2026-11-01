"""RAPL power cap adapter -- stores chunks via Intel RAPL power cap sysfs commitment.

In-process dict is the primary storage.  The first 8 bytes of the chunk are
encoded as an integer and written to the RAPL power_limit_uw (microwatt) file
as a visible commitment (observable via `powertop`/`rapl-read`).
Linux Intel RAPL required.  Writing may require root.

No external deps beyond stdlib.
"""

from __future__ import annotations

import asyncio
import glob
import json
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("rapl-power adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "rapl-power"
_RAPL_BASE = "/sys/class/powercap/intel-rapl"
_API_DOCS_URL  = "https://www.kernel.org/doc/html/latest/power/powercap/powercap.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:42bb9ef585871586"
_AUTH_TYPE     = "none"


class RaplPowerAdapter(Adapter):
    """Scatter chunks via Intel RAPL power cap sysfs commitment."""

    def __init__(
        self,
        *,
        rapl_path: str = "",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._rapl_path = rapl_path or self._find_rapl()
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    @staticmethod
    def _find_rapl() -> str:
        matches = glob.glob(f"{_RAPL_BASE}/intel-rapl:*/constraint_0_power_limit_uw")
        if matches:
            return matches[0]
        direct = f"{_RAPL_BASE}/constraint_0_power_limit_uw"
        import os
        return direct if os.path.exists(direct) else ""

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "rapl-power", "platform": "linux", "covert-channel": "power"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex

        if self._rapl_path and data:
            padded = data[:8].ljust(8, b"\x00")
            power_val = int.from_bytes(padded, "big") % 200_000_000
            power_val = max(1_000_000, power_val)
            try:
                with open(self._rapl_path, "w") as f:
                    f.write(f"{power_val}\n")
            except OSError:
                pass

        location = json.dumps({"token": token})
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
                    out.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token}),
                    ))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        import os
        return bool(self._rapl_path and os.path.exists(self._rapl_path))
