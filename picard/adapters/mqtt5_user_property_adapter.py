"""MQTT 5.0 user-property adapter -- stores chunks in MQTT PUBLISH user properties.

Publishes messages to an MQTT 5.0 broker with the chunk stored in a
user property named "picard-chunk".  Requires Mosquitto 2.0+ or any
MQTT 5.0-compatible broker.

Requires: pip install picard-store[mqtt5]  (gmqtt)
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mqtt5-user-property"
_API_DOCS_URL  = "https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html"
_API_VERSION   = "5.0"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_USER_PROP_KEY = "picard-chunk"


class MQTT5UserPropertyAdapter(Adapter):
    """Scatter chunks into MQTT 5.0 PUBLISH user properties."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 1883,
        topic: str = "picard/chunks",
        username: str = "",
        password: str = "",
        tls: bool = False,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._host = host
        self._port = port
        self._topic = topic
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
            tags={
                "requires": "gmqtt",
                "substrate": "mqtt5-user-property",
                "broker": f"{self._host}:{self._port}",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from gmqtt import Client as MQTTClient
            from gmqtt.mqtt.constants import MQTTv50
        except ImportError:
            raise ImportError("gmqtt required: pip install gmqtt")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        client_id = f"picard-{uuid.uuid4().hex[:8]}"
        chunk_id = uuid.uuid4().hex

        async def _publish():
            stop_event = asyncio.Event()
            client = MQTTClient(client_id)

            @client.on_connect
            def on_connect(client, flags, rc, properties):
                pass

            if self._username:
                client.set_auth_credentials(self._username, self._password)
            await client.connect(
                self._host, port=self._port, ssl=self._tls, version=MQTTv50
            )
            client.publish(
                self._topic,
                payload=chunk_id.encode(),
                user_properties={_USER_PROP_KEY: encoded_chunk, "picard-id": chunk_id},
            )
            await asyncio.sleep(0.5)
            await client.disconnect()

        await _publish()
        location = f"mqtt5-user-property://{self._host}:{self._port}/{chunk_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raise KeyError(
            f"chunk not in in-process registry: {ref.location}. "
            "MQTT5 user properties are not persistently stored by default brokers."
        )

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location in self._registry:
            del self._registry[ref.location]
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        refs = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            from gmqtt import Client as MQTTClient
            from gmqtt.mqtt.constants import MQTTv50
        except ImportError:
            return False
        try:
            client = MQTTClient(f"picard-hc-{uuid.uuid4().hex[:6]}")
            connected = asyncio.Event()

            @client.on_connect
            def on_connect(c, flags, rc, props):
                connected.set()

            if self._username:
                client.set_auth_credentials(self._username, self._password)
            await client.connect(
                self._host, port=self._port, ssl=self._tls, version=MQTTv50
            )
            await asyncio.wait_for(connected.wait(), timeout=3)
            await client.disconnect()
            return True
        except Exception:
            return False
