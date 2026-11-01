"""Monday.com item adapter -- stores chunks as Monday.com item column values.

Requires a board with a long-text column named 'picard_data'.
Requires: aiohttp, a Monday.com API key, board ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "monday-item"
_API_URL       = "https://api.monday.com/v2"
_API_DOCS_URL  = "https://developer.monday.com/apps/docs/mondayapi"
_API_VERSION   = "v2"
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


class MondayItemAdapter(Adapter):

    def __init__(self, *, api_key: str = "", board_id: str = "") -> None:
        self._api_key = api_key
        self._board_id = board_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._api_key,
                "Content-Type": "application/json",
                "API-Version": "2024-01",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,monday-api-key", "substrate": "monday-item-column"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        item_name = f"picard:{manifest_id}:{token}"
        col_values = json.dumps({"picard_data": {"text": encoded_chunk}})
        mutation = """
        mutation CreateItem($board: ID!, $name: String!, $colVals: JSON!) {
          create_item(board_id: $board, item_name: $name, column_values: $colVals) { id }
        }
        """
        session = await self._get_session()
        async with session.post(_API_URL, json={
            "query": mutation,
            "variables": {"board": self._board_id, "name": item_name, "colVals": col_values},
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        item_id = data["data"]["create_item"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "item_id": item_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        query = """
        query GetItem($ids: [ID!]!) {
          items(ids: $ids) { column_values(ids: ["picard_data"]) { value } }
        }
        """
        session = await self._get_session()
        async with session.post(_API_URL, json={
            "query": query, "variables": {"ids": [loc["item_id"]]},
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        raw = data["data"]["items"][0]["column_values"][0]["value"]
        chunk = json.loads(raw).get("text", raw) if raw and raw.startswith("{") else raw
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        mutation = """
        mutation DeleteItem($id: ID!) { delete_item(item_id: $id) { id } }
        """
        session = await self._get_session()
        async with session.post(_API_URL, json={
            "query": mutation, "variables": {"id": loc["item_id"]},
        }) as resp:
            resp.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            query = """
            query ListItems($board: ID!, $cursor: String) {
              boards(ids: [$board]) {
                items_page(limit: 100, cursor: $cursor) {
                  cursor
                  items { id name }
                }
              }
            }
            """
            cursor = None
            while True:
                async with session.post(_API_URL, json={
                    "query": query, "variables": {"board": self._board_id, "cursor": cursor},
                }) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                page = data["data"]["boards"][0]["items_page"]
                for item in page.get("items", []):
                    name = item.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "item_id": item["id"],
                                                      "manifest": manifest_id}),
                            ))
                cursor = page.get("cursor")
                if not cursor:
                    break
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "item_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.post(_API_URL, json={"query": "query { me { id } }"}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
