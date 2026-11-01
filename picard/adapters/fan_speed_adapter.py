"""Fan speed adapter -- stores chunks via Linux hwmon fan PWM as protocol commitment.

In-process dict is the primary storage.  The first byte of the chunk is written
to a sysfs PWM control file as a visible commitment (observable via `sensors`).
Linux hwmon required.  Writing PWM may require root or group membership.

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
    raise ImportError("fan-speed adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "fan-speed"
_API_DOCS_URL  = "https://www.kernel.org/doc/html/latest/hwmon/sysfs-interface.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8fd8b0e55f27c57d"
_AUTH_TYPE     = "none"


class FanSpeedAdapter(Adapter):
    """Scatter chunks via hwmon fan PWM sysfs commitment."""

    def __init__(
        self,
        *,
        pwm_path: str = "",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._pwm_path = pwm_path or self._find_pwm()
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    @staticmethod
    def _find_pwm() -> str:
        matches = glob.glob("/sys/class/hwmon/hwmon*/pwm1")
        return matches[0] if matches else ""

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "fan-speed", "platform": "linux", "covert-channel": "physical"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex

        if self._pwm_path and data:
            commitment_byte = data[0]
            try:
                enable_path = self._pwm_path.replace("pwm1", "pwm1_enable")
                with open(enable_path, "w") as f:
                    f.write("1\n")
            except OSError:
                pass
            try:
                with open(self._pwm_path, "w") as f:
                    f.write(f"{commitment_byte}\n")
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
        return bool(self._pwm_path and os.path.exists(self._pwm_path))
