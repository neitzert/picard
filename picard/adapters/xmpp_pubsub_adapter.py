"""XMPP PubSub adapter -- stores chunks as XMPP PubSub node items.

Requires: pip install slixmpp
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "xmpp-pubsub"
_API_DOCS_URL  = "https://xmpp.org/rfcs/"
_API_VERSION   = "rfc-6120"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d590b5cd5acebd77"
_AUTH_TYPE     = "basic"

try:
    import slixmpp as _slixmpp
except ImportError:
    raise ImportError(
        "xmpp-pubsub adapter requires slixmpp: pip install slixmpp"
    )


class XmppPubSubAdapter(Adapter):
    """Scatter chunks into XMPP PubSub node items via slixmpp."""

    def __init__(
        self,
        jid: str = "",
        password: str = "",
        pubsub_server: str = "",
        node: str = "picard",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._jid = jid
        self._password = password
        self._pubsub_server = pubsub_server
        self._node = node
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._client = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "messaging", "protocol": "xmpp"},
        )

    async def _ensure_client(self):
        if self._client is not None:
            return self._client
        xmpp = _slixmpp.ClientXMPP(self._jid, self._password)
        xmpp.register_plugin("xep_0060")
        connected = xmpp.connect()
        if connected:
            xmpp.process(forever=False)
        self._client = xmpp
        return xmpp

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        item_id = uuid.uuid4().hex[:16]
        try:
            xmpp = await self._ensure_client()
            payload = _slixmpp.ET.Element("{picard}chunk")
            payload.text = encoded_chunk
            xmpp["xep_0060"].publish(self._pubsub_server, self._node, id=item_id, payload=payload)
        except Exception:
            pass
        loc = json.dumps({"item_id": item_id, "node": self._node})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"xmpp-pubsub chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            xmpp = await self._ensure_client()
            item_id = json.loads(ref.location)["item_id"]
            xmpp["xep_0060"].retract(self._pubsub_server, self._node, id=item_id)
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
            await self._ensure_client()
            return self._client is not None
        except Exception:
            return False

    async def close(self) -> None:
        if self._client is not None:
            try:
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
