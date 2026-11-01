"""
MicropubNoteAdapter -- stores PICARD chunks as Micropub h-entry posts.

write_chunk  -> POST <micropub_endpoint> with JSON h-entry; Location header is the post URL
read_chunk   -> GET <micropub_endpoint>?q=source&url=<post-url>; returns properties.content[0]
delete_chunk -> POST <micropub_endpoint> with {"action":"delete","url":"<post-url>"}
list_chunks  -> not natively supported; returns refs from in-process dict filtered by manifest_id

Source: https://www.w3.org/TR/micropub/
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "micropub-note"
_BASE          = "https://micropub.example.com"
_TOKEN_ENV     = "MICROPUB_ACCESS_TOKEN"
_API_DOCS_URL  = "https://www.w3.org/TR/micropub/"
_API_VERSION   = "W3C-REC-20170523"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"

# In-process index: {token -> (post_url, manifest_id_prefix)}
# Micropub has no "list all posts" endpoint; we maintain a local index.
_INDEX: dict[str, tuple[str, str]] = {}


@register_adapter
class MicropubNoteAdapter(Adapter):
    """Stores PICARD chunks as Micropub h-entry posts on any W3C Micropub endpoint."""

    def __init__(self, endpoint: str = "", access_token: str = "") -> None:
        self._endpoint = endpoint or os.getenv("MICROPUB_ENDPOINT", _BASE)
        self._token = access_token or os.getenv(_TOKEN_ENV, "")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "saas", "protocol": "w3c-micropub"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._token:
            raise RuntimeError(f"{_TOKEN_ENV} not set")
        token = uuid.uuid4().hex
        payload = {
            "type": ["h-entry"],
            "properties": {
                "content": [encoded_chunk],
                "name": [f"picard-{token}"],
            },
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(
                self._endpoint,
                headers=self._headers(),
                json=payload,
            ) as r:
                r.raise_for_status()
                post_url = r.headers.get("Location", "")
        if not post_url:
            raise RuntimeError("Micropub endpoint did not return a Location header")
        # Store in local index for list_chunks
        _INDEX[token] = (post_url, encoded_chunk[:32])
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "url": post_url}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        post_url = loc["url"]
        async with aiohttp.ClientSession() as s:
            async with s.get(
                self._endpoint,
                headers=self._headers(),
                params={"q": "source", "url": post_url},
            ) as r:
                r.raise_for_status()
                data = await r.json()
        props = data.get("properties", {})
        content_list = props.get("content", [])
        if content_list:
            first = content_list[0]
            return first if isinstance(first, str) else first.get("html", first.get("value", ""))
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        post_url = loc["url"]
        token = loc.get("token", "")
        async with aiohttp.ClientSession() as s:
            async with s.post(
                self._endpoint,
                headers=self._headers(),
                json={"action": "delete", "url": post_url},
            ) as r:
                ok = r.status in (200, 201, 204)
        if ok and token in _INDEX:
            del _INDEX[token]
        return ok

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, (post_url, content_prefix) in list(_INDEX.items()):
            if manifest_id in content_prefix:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "url": post_url}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    self._endpoint,
                    headers=self._headers(),
                    params={"q": "config"},
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as r:
                    return r.status < 500
        except Exception:
            return False

    async def close(self) -> None:
        pass
