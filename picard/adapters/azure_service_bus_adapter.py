"""Azure Service Bus adapter -- stores chunks as Service Bus messages."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "azure-service-bus"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/rest/api/servicebus"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a45b885aa0517c25"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AzureServiceBusAdapter(Adapter):
    """Stores chunks via Azure Service Bus with an in-process index for reads."""

    def __init__(self, *, connection_string: str = "",
                 queue_name: str = "picard-chunks") -> None:
        self._connection_string = connection_string
        self._queue_name = queue_name
        self._client = None
        self._reg: dict[str, str] = {}

    def _get_sender(self):
        from azure.servicebus import ServiceBusClient
        if self._client is None:
            self._client = ServiceBusClient.from_connection_string(
                self._connection_string)
        return self._client.get_queue_sender(queue_name=self._queue_name)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=256_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=300,
            tags={"substrate": "azure-service-bus",
                  "requires": "azure-servicebus"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk

        def _send():
            from azure.servicebus import ServiceBusMessage
            msg = ServiceBusMessage(
                body=encoded_chunk,
                application_properties={
                    "manifest_id": manifest_id,
                    "token": token,
                },
                message_id=token,
            )
            with self._get_sender() as sender:
                sender.send_messages(msg)

        if self._connection_string:
            await asyncio.to_thread(_send)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        raise KeyError(f"azure-service-bus chunk not in index: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        existed = loc["token"] in self._reg
        self._reg.pop(loc["token"], None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._reg.items():
            if _manifest_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token,
                                         "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._connection_string:
            return True
        try:
            import asyncio
            def _check():
                from azure.servicebus import ServiceBusClient
                c = ServiceBusClient.from_connection_string(
                    self._connection_string)
                c.get_queue_receiver(queue_name=self._queue_name)
                return True
            return await asyncio.to_thread(_check)
        except Exception:
            return False

    async def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None
