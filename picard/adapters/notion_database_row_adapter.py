"""Notion database row adapter -- stores chunks as rows in a Notion database.

Distinct from notion_page_adapter (which stores in page body). This adapter
targets a Notion database and stores one row per chunk.

Requires: httpx
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "notion-database-row"
_NOTION_API    = "https://api.notion.com/v1"
_API_DOCS_URL  = "https://developers.notion.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:23d9fb5aed7bd97b"
_AUTH_TYPE     = "bearer"
_NOTION_VERSION = "2022-06-28"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NotionDatabaseRowAdapter(Adapter):

    def __init__(self, *, api_key: str = "", database_id: str = "") -> None:
        self._api_key = api_key
        self._database_id = database_id

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Notion-Version": _NOTION_VERSION,
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=2000,
            persistent=True,
            ordered=False,
            tags={"substrate": "notion", "type": "database"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import httpx
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        payload = {
            "parent": {"database_id": self._database_id},
            "properties": {
                "Token": {"title": [{"text": {"content": token}}]},
                "Chunk": {"rich_text": [{"text": {"content": encoded_chunk[:2000]}}]},
                "ManifestId": {"rich_text": [{"text": {"content": manifest_id}}]},
            },
        }
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{_NOTION_API}/pages", headers=self._headers(), json=payload)
            r.raise_for_status()
            page_id = r.json()["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"page_id": page_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import httpx
        loc = json.loads(ref.location)
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{_NOTION_API}/pages/{loc['page_id']}", headers=self._headers())
            r.raise_for_status()
            props = r.json()["properties"]
            rt = props.get("Chunk", {}).get("rich_text", [])
            return rt[0]["text"]["content"] if rt else ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import httpx
        loc = json.loads(ref.location)
        async with httpx.AsyncClient() as client:
            r = await client.patch(
                f"{_NOTION_API}/pages/{loc['page_id']}",
                headers=self._headers(),
                json={"archived": True},
            )
            r.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import httpx
        refs = []
        cursor = None
        async with httpx.AsyncClient() as client:
            while True:
                body: dict = {
                    "filter": {
                        "property": "ManifestId",
                        "rich_text": {"equals": manifest_id},
                    },
                    "page_size": 100,
                }
                if cursor:
                    body["start_cursor"] = cursor
                r = await client.post(
                    f"{_NOTION_API}/databases/{self._database_id}/query",
                    headers=self._headers(),
                    json=body,
                )
                r.raise_for_status()
                data = r.json()
                for page in data.get("results", []):
                    page_id = page["id"]
                    props = page["properties"]
                    title = props.get("Token", {}).get("title", [])
                    token = title[0]["text"]["content"] if title else ""
                    loc = json.dumps({"page_id": page_id, "token": token})
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
                if not data.get("has_more"):
                    break
                cursor = data.get("next_cursor")
        return refs

    async def health_check(self) -> bool:
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                r = await client.get(
                    f"{_NOTION_API}/databases/{self._database_id}",
                    headers=self._headers(),
                    timeout=5,
                )
                return r.status_code < 500
        except Exception:
            return False
