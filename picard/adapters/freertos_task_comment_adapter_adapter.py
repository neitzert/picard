"""
freertos-task-comment-adapter adapter -- stores chunks in Freertos via REST API.
"""
from __future__ import annotations
import json, os
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "freertos-task-comment-adapter"
_TOKEN_ENV = "FREERTOS_TASK_COMMENT_ADAPTER_API_TOKEN"
_API_DOCS_URL  = "https://www.freertos.org/Documentation/01-FreeRTOS-quick-start/01-Beginners-guide/01-RTOS-fundamentals"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:28cc223d01d532cf"
_AUTH_TYPE     = "bearer"
_BASE_DEFAULT = "https://api.freertos.com/v1"


class FreertosTaskCommentAdapterAdapter(Adapter):
    """Store chunks in Freertos via REST API."""

    def __init__(self, api_token: str = "", base_url: str = "", *, max_chunk_bytes: int = 65_536) -> None:
        self._token = api_token or os.environ.get(_TOKEN_ENV, "")
        base_env = _TOKEN_ENV.replace("_API_TOKEN", "_BASE_URL")
        self._base = (base_url or os.environ.get(base_env, "") or _BASE_DEFAULT).rstrip("/")
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={'substrate': 'embedded-rtos', 'provider': 'freertos'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        headers = {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self._base + "/notes",
                headers=headers,
                json={"content": encoded_chunk},
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        item_id = data.get("id") or data.get("ID") or data.get("uid") or data.get("name")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": str(item_id)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        item_id = loc["id"]
        headers = {"Authorization": f"Bearer {self._token}"}
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._base}/notes/{item_id}",
                headers=headers,
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data.get("content") or data.get("body") or data.get("note") or ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        item_id = loc["id"]
        headers = {"Authorization": f"Bearer {self._token}"}
        async with aiohttp.ClientSession() as session:
            async with session.delete(
                f"{self._base}/notes/{item_id}",
                headers=headers,
            ) as resp:
                return resp.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self._base + "/notes", headers=headers) as resp:
                    if resp.status >= 400:
                        return []
                    items = await resp.json()
        except Exception:
            return []
        if isinstance(items, dict):
            items = items.get("items") or items.get("data") or items.get("results") or []
        if not isinstance(items, list):
            return []
        refs = []
        for item in items:
            content = item.get("content") or item.get("body") or item.get("note") or ""
            if manifest_id in str(content):
                item_id = item.get("id") or item.get("ID")
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": str(item_id)})))
        return refs

    async def health_check(self) -> bool:
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self._base + "/notes", headers=headers) as resp:
                    return resp.status < 500
        except Exception:
            return False

    async def close(self) -> None:
        pass
