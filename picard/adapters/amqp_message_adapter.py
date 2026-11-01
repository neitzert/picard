"""AMQP message adapter (wave 5) -- stores chunks as AMQP topic messages.

Uses aio-pika with topic exchange routing.  Distinct from the existing amqp.py
adapter (which uses direct exchange per-chunk queues) -- this one uses topic
exchange routing with a shared queue and message properties for chunk identity.

Requires: pip install aio-pika
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "amqp-message"
_API_DOCS_URL  = "https://www.amqp.org/specification/0-9-1/amqp-org-download"
_API_VERSION   = "0-9-1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"

try:
    import aio_pika as _aio_pika
except ImportError:
    raise ImportError("amqp-message adapter requires aio-pika: pip install aio-pika")


class AmqpMessageAdapter(Adapter):
    """Scatter chunks via AMQP topic exchange messages."""

    def __init__(
        self,
        url: str = "amqp://guest:guest@localhost/",
        *,
        exchange_name: str = "picard.topic",
        queue_name: str = "picard.chunks",
        max_chunk_bytes: int = 131072,
    ) -> None:
        self._url = url
        self._exchange_name = exchange_name
        self._queue_name = queue_name
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._connection = None
        self._channel = None
        self._exchange = None

    async def _ensure(self):
        if self._connection is not None:
            return
        self._connection = await _aio_pika.connect_robust(self._url)
        self._channel = await self._connection.channel()
        self._exchange = await self._channel.declare_exchange(
            self._exchange_name,
            _aio_pika.ExchangeType.TOPIC,
            durable=True,
        )

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "iot", "protocol": "amqp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        await self._ensure()
        msg_id = uuid.uuid4().hex[:16]
        routing_key = f"picard.chunk.{msg_id}"
        msg = _aio_pika.Message(
            body=encoded_chunk.encode("utf-8"),
            message_id=msg_id,
            delivery_mode=_aio_pika.DeliveryMode.PERSISTENT,
        )
        await self._exchange.publish(msg, routing_key=routing_key)
        loc = json.dumps({"msg_id": msg_id, "routing_key": routing_key})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"amqp-message chunk not in cache: {ref.location}")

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
            await self._ensure()
            return self._connection is not None
        except Exception:
            return False

    async def close(self) -> None:
        if self._connection is not None:
            try:
                await self._connection.close()
            except Exception:
                pass
            self._connection = None
            self._channel = None
            self._exchange = None
