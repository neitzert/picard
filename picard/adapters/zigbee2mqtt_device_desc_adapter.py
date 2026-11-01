"""zigbee2mqtt-device-desc adapter -- stores chunks via Zigbee2MQTT MQTT topics.

Requires: asyncio-mqtt (optional, falls back to in-memory dict)
Credentials: ZIGBEE2MQTT_HOST (default: localhost), MQTT_PORT (default: 1883)
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "zigbee2mqtt-device-desc"
_API_DOCS_URL  = "https://www.zigbee2mqtt.io/guide/configuration/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ff2e3811132f68ff"
_AUTH_TYPE     = "none"
_TOPIC_PREFIX = "zigbee2mqtt/bridge/config/device_options"

_fallback_store: dict[str, str] = {}


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class Zigbee2MqttDeviceDescAdapter(Adapter):
    """Store chunks in Zigbee2MQTT device description fields via MQTT publish.

    Falls back to an in-memory dict store when asyncio-mqtt is not installed.
    """

    def __init__(
        self,
        *,
        host: str = "",
        port: int = 0,
    ) -> None:
        self._host = host or os.getenv("ZIGBEE2MQTT_HOST", "localhost")
        self._port = port or int(os.getenv("MQTT_PORT", "1883"))
        self._has_mqtt: bool | None = None

    def _check_mqtt(self) -> bool:
        if self._has_mqtt is None:
            try:
                import asyncio_mqtt  # noqa: F401
                self._has_mqtt = True
            except ImportError:
                self._has_mqtt = False
        return self._has_mqtt  # type: ignore[return-value]

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=500,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "zigbee2mqtt", "type": "iot"},
        )

    async def _mqtt_publish(self, key: str, payload: str) -> None:
        import asyncio_mqtt as aiomqtt

        async with aiomqtt.Client(self._host, port=self._port) as client:
            message = json.dumps({"friendly_name": key, "options": {"description": payload}})
            await client.publish(_TOPIC_PREFIX, message)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        key = (
            f"picard_{manifest_id}_{uuid.uuid4().hex[:12]}"
            if manifest_id
            else f"picard_{uuid.uuid4().hex[:12]}"
        )
        _fallback_store[key] = encoded_chunk
        if self._check_mqtt():
            try:
                await self._mqtt_publish(key, encoded_chunk)
            except Exception:
                pass
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"key": key}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        key = json.loads(ref.location)["key"]
        if key in _fallback_store:
            return _fallback_store[key]
        raise KeyError(f"chunk {key} not in fallback store (MQTT is write-only)")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        key = json.loads(ref.location)["key"]
        existed = key in _fallback_store
        _fallback_store.pop(key, None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard_{manifest_id}_"
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"key": k}))
            for k in _fallback_store
            if k.startswith(prefix)
        ]

    async def health_check(self) -> bool:
        if not self._check_mqtt():
            return True
        try:
            import asyncio_mqtt as aiomqtt

            async with aiomqtt.Client(self._host, port=self._port):
                return True
        except Exception:
            return False
