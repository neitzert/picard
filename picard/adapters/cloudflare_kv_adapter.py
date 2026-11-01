"""Cloudflare Workers KV adapter -- stores chunks in Cloudflare KV namespaces."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "cloudflare-kv"
_API_BASE      = "https://api.cloudflare.com/client/v4"
_API_DOCS_URL  = "https://developers.cloudflare.com/api/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class CloudflareKVAdapter(Adapter):
    """Scatter chunks into Cloudflare Workers KV namespace keys."""

    def __init__(
        self,
        account_id: str = "",
        namespace_id: str = "",
        api_token: str = "",
        *,
        max_chunk_bytes: int = 26214400,
    ) -> None:
        self._account_id = account_id
        self._namespace_id = namespace_id
        self._api_token = api_token
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "cloud-storage", "platform": "cloudflare"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_token}"}

    def _base_url(self) -> str:
        return f"{_API_BASE}/accounts/{self._account_id}/storage/kv/namespaces/{self._namespace_id}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        key = f"picard:{uuid.uuid4().hex}"
        async with session.put(
            f"{self._base_url()}/values/{key}",
            headers=self._headers(),
            data=encoded_chunk.encode("utf-8"),
        ) as resp:
            resp.raise_for_status()
        loc = json.dumps({"key": key})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        key = json.loads(ref.location)["key"]
        async with session.get(
            f"{self._base_url()}/values/{key}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            return (await resp.read()).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        session = await self._get_session()
        key = json.loads(ref.location)["key"]
        try:
            async with session.delete(
                f"{self._base_url()}/values/{key}",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        cursor = None
        while True:
            params: dict = {"limit": 1000, "prefix": "picard:"}
            if cursor:
                params["cursor"] = cursor
            async with session.get(
                f"{self._base_url()}/keys",
                headers=self._headers(),
                params=params,
            ) as resp:
                if resp.status != 200:
                    break
                data = await resp.json()
                for item in data.get("result", []):
                    key = item["name"]
                    async with session.get(
                        f"{self._base_url()}/values/{key}",
                        headers=self._headers(),
                    ) as vresp:
                        if vresp.status == 200:
                            content = (await vresp.read()).decode("utf-8", errors="replace")
                            if manifest_id in content:
                                refs.append(StoredChunkRef(
                                    adapter_name=_ADAPTER_NAME,
                                    location=json.dumps({"key": key}),
                                ))
                cursor = data.get("result_info", {}).get("cursor")
                if not cursor:
                    break
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base_url()}/keys",
                headers=self._headers(),
                params={"limit": 1},
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
