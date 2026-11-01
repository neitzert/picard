"""openhab-item adapter -- stores chunks as openHAB Item metadata.

Requires: aiohttp
Credentials: OPENHAB_HOST, OPENHAB_TOKEN
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "openhab-item"
_METADATA_NS   = "picard"
_API_DOCS_URL  = "https://www.openhab.org/docs/configuration/restdocs.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class OpenHabItemAdapter(Adapter):
    """Store chunks as openHAB Item metadata via the REST API."""

    def __init__(
        self,
        *,
        host: str = "",
        token: str = "",
    ) -> None:
        self._host = (host or os.getenv("OPENHAB_HOST", "localhost:8080")).rstrip("/")
        self._token = token or os.getenv("OPENHAB_TOKEN", "")

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._token:
            h["X-OPENHAB-TOKEN"] = self._token
        return h

    def _item_name(self, chunk_key: str) -> str:
        safe = chunk_key.replace("-", "_").replace(":", "_")[:40]
        return f"Picard_{safe}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=16 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "openhab", "type": "iot"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_key = (
            f"{manifest_id}_{uuid.uuid4().hex[:12]}"
            if manifest_id
            else uuid.uuid4().hex[:16]
        )
        item_name = self._item_name(chunk_key)

        item_url = f"http://{self._host}/rest/items/{item_name}"
        item_body = {"type": "String", "name": item_name, "label": f"PICARD chunk {chunk_key}"}
        async with aiohttp.ClientSession() as session:
            async with session.put(item_url, json=item_body, headers=self._headers()):
                pass

            meta_url = f"http://{self._host}/rest/items/{item_name}/metadata/{_METADATA_NS}"
            meta_body = {
                "value": encoded_chunk,
                "config": {"manifest_id": manifest_id, "chunk_key": chunk_key},
            }
            async with session.put(meta_url, json=meta_body, headers=self._headers()) as resp:
                resp.raise_for_status()

        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"item_name": item_name}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        item_name = json.loads(ref.location)["item_name"]
        url = f"http://{self._host}/rest/items/{item_name}/metadata/{_METADATA_NS}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        item_name = json.loads(ref.location)["item_name"]
        url = f"http://{self._host}/rest/items/{item_name}/metadata/{_METADATA_NS}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(url, headers=self._headers()) as resp:
                    return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        url = f"http://{self._host}/rest/items"
        params = {"fields": "name,metadata", "metadata": _METADATA_NS}
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, headers=self._headers()) as resp:
                if resp.status != 200:
                    return []
                items = await resp.json()
        refs = []
        for item in items:
            meta = item.get("metadata", {}).get(_METADATA_NS, {})
            if meta.get("config", {}).get("manifest_id") == manifest_id:
                refs.append(
                    StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"item_name": item["name"]}),
                    )
                )
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"http://{self._host}/rest/"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._headers()) as resp:
                    return resp.status == 200
        except Exception:
            return False
