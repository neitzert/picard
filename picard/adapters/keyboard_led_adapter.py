"""Keyboard LED adapter -- stores chunks as LED on/off bitmask via Linux sysfs.

In-process dict is the primary storage.  The lower bits of the first chunk byte
are written to keyboard LED sysfs brightness files as a visible commitment
(caps lock, num lock, scroll lock states observable by the user).
Linux LED class required.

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
    raise ImportError("keyboard-led adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "keyboard-led"
_API_DOCS_URL  = "https://www.kernel.org/doc/html/latest/leds/leds-class.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f9f88f7752955f3d"
_AUTH_TYPE     = "none"
_LED_NAMES = ("input*::capslock", "input*::numlock", "input*::scrolllock")


class KeyboardLedAdapter(Adapter):
    """Scatter chunks via keyboard LED sysfs brightness commitment."""

    def __init__(
        self,
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._max = max_chunk_bytes
        self._led_paths: list[str] = self._find_leds()
        self._registry: dict[str, str] = {}

    @staticmethod
    def _find_leds() -> list[str]:
        paths = []
        for pattern in _LED_NAMES:
            found = glob.glob(f"/sys/class/leds/{pattern}/brightness")
            paths.extend(found[:1])
        return paths

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "keyboard-led", "platform": "linux", "covert-channel": "visual"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex

        if self._led_paths and data:
            bitmask = data[0] & 0x07
            for bit, path in enumerate(self._led_paths[:3]):
                value = (bitmask >> bit) & 1
                try:
                    with open(path, "w") as f:
                        f.write(f"{value}\n")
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
        return len(self._led_paths) > 0
