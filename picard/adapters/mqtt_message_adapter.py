"""MQTT message adapter -- stores chunks as MQTT topic messages.

Requires: pip install aiomqtt
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "mqtt-message"
_API_DOCS_URL  = "https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html"
_API_VERSION   = "v5.0"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

try:
    import aiomqtt as _aiomqtt
except ImportError:
    raise ImportError("mqtt-message adapter requires aiomqtt: pip install aiomqtt")


class MqttMessageAdapter(Adapter):
    """Scatter chunks into MQTT topic messages."""

    def __init__(
        self,
        hostname: str = "localhost",
        port: int = 1883,
        *,
        username: str = "",
        password: str = "",
        topic_prefix: str = "picard",
        max_chunk_bytes: int = 268435456,
    ) -> None:
        self._hostname = hostname
        self._port = port
        self._username = username
        self._password = password
        self._topic_prefix = topic_prefix
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "iot", "protocol": "mqtt"},
        )

    def _topic(self, chunk_id: str) -> str:
        return f"{self._topic_prefix}/{chunk_id[:2]}/{chunk_id}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        topic = self._topic(chunk_id)
        kwargs: dict = {"hostname": self._hostname, "port": self._port}
        if self._username:
            kwargs["username"] = self._username
            kwargs["password"] = self._password
        async with _aiomqtt.Client(**kwargs) as client:
            await client.publish(topic, encoded_chunk.encode("utf-8"), retain=True)
        loc = json.dumps({"topic": topic, "chunk_id": chunk_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        loc = json.loads(ref.location)
        topic = loc["topic"]
        kwargs: dict = {"hostname": self._hostname, "port": self._port}
        if self._username:
            kwargs["username"] = self._username
            kwargs["password"] = self._password
        async with _aiomqtt.Client(**kwargs) as client:
            async with client.messages() as messages:
                await client.subscribe(topic)
                async for msg in messages:
                    return msg.payload.decode("utf-8")
        raise KeyError(f"mqtt-message chunk not found: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            loc = json.loads(ref.location)
            topic = loc["topic"]
            kwargs: dict = {"hostname": self._hostname, "port": self._port}
            if self._username:
                kwargs["username"] = self._username
                kwargs["password"] = self._password
            async with _aiomqtt.Client(**kwargs) as client:
                await client.publish(topic, b"", retain=True)
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            kwargs: dict = {"hostname": self._hostname, "port": self._port}
            if self._username:
                kwargs["username"] = self._username
                kwargs["password"] = self._password
            async with _aiomqtt.Client(**kwargs):
                return True
        except Exception:
            return False
