"""cloudflare-kv-namespace adapter -- stores chunks in a Cloudflare Workers KV namespace.

Requires: aiohttp
Credentials: CF_API_TOKEN, CF_ACCOUNT_ID, CF_KV_NAMESPACE_ID
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "cloudflare-kv-namespace"
_BASE          = "https://api.cloudflare.com/client/v4"
_API_DOCS_URL  = "https://developers.cloudflare.com/api/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CloudflareKvNamespaceAdapter(Adapter):
    """Store chunks as KV values in a Cloudflare Workers KV namespace."""

    def __init__(
        self,
        *,
        api_token: str = "",
        account_id: str = "",
        namespace_id: str = "",
    ) -> None:
        self._token = api_token or os.getenv("CF_API_TOKEN", "")
        self._account = account_id or os.getenv("CF_ACCOUNT_ID", "")
        self._ns = namespace_id or os.getenv("CF_KV_NAMESPACE_ID", "")

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=25 * 1024 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "cloudflare-kv", "type": "cdn"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        key = f"picard:{manifest_id}:{uuid.uuid4().hex}" if manifest_id else f"picard:{uuid.uuid4().hex}"
        url = f"{_BASE}/accounts/{self._account}/storage/kv/namespaces/{self._ns}/values/{key}"
        async with aiohttp.ClientSession() as session:
            async with session.put(url, data=encoded_chunk.encode(), headers=self._headers()) as resp:
                resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"key": key}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        key = json.loads(ref.location)["key"]
        url = f"{_BASE}/accounts/{self._account}/storage/kv/namespaces/{self._ns}/values/{key}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                resp.raise_for_status()
                return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        key = json.loads(ref.location)["key"]
        url = f"{_BASE}/accounts/{self._account}/storage/kv/namespaces/{self._ns}/values/{key}"
        async with aiohttp.ClientSession() as session:
            async with session.delete(url, headers=self._headers()) as resp:
                return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        prefix = f"picard:{manifest_id}:"
        url = f"{_BASE}/accounts/{self._account}/storage/kv/namespaces/{self._ns}/keys"
        refs = []
        cursor = None
        async with aiohttp.ClientSession() as session:
            while True:
                params: dict = {"prefix": prefix, "limit": 1000}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(url, params=params, headers=self._headers()) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
                for item in data.get("result", []):
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"key": item["name"]})))
                info = data.get("result_info", {})
                cursor = info.get("cursor")
                if not cursor:
                    break
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"{_BASE}/accounts/{self._account}/storage/kv/namespaces/{self._ns}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._headers()) as resp:
                    return resp.status == 200
        except Exception:
            return False
