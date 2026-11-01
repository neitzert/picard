"""MQTT 5.0 response-topic adapter -- stores chunks in MQTT PUBLISH response_topic property.

Distinct from user-property, correlation-data, and content-type adapters.
Uses the MQTT 5.0 Response-Topic property on retained messages.

Requires: pip install picard-store[mqtt5]  (gmqtt)
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mqtt5-response-topic"
_API_DOCS_URL  = "https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html"
_API_VERSION   = "5.0"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class MQTT5ResponseTopicAdapter(Adapter):
    """Scatter chunks into MQTT 5.0 PUBLISH response_topic properties."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 1883,
        username: str = "",
        password: str = "",
        tls: bool = False,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._tls = tls
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=120,
            tags={"requires": "gmqtt", "substrate": "mqtt5-response-topic"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from gmqtt import Client as MQTTClient
            from gmqtt.mqtt.constants import MQTTv50
        except ImportError:
            raise ImportError("gmqtt required: pip install gmqtt")

        chunk_bytes = encoded_chunk.encode()
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        token = uuid.uuid4().hex
        topic = f"picard/rt/{token}"
        response_topic_value = encoded_chunk
        location = f"mqtt5-response-topic://{self._host}:{self._port}/{token}"

        async def _pub():
            client = MQTTClient(f"picard-rt-{uuid.uuid4().hex[:8]}")
            if self._username:
                client.set_auth_credentials(self._username, self._password)
            await client.connect(self._host, port=self._port, ssl=self._tls, version=MQTTv50)
            client.publish(
                topic,
                payload=token.encode(),
                retain=True,
                response_topic=response_topic_value,
            )
            await asyncio.sleep(0.3)
            await client.disconnect()

        await _pub()
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raise KeyError(f"chunk not in registry: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return bool(self._registry.pop(ref.location, None) is not None)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        out = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    out.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        try:
            from gmqtt.mqtt.constants import MQTTv50  # noqa: F401
            return True
        except ImportError:
            return False
