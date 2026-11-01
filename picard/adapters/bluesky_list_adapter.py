"""Bluesky list adapter -- stores chunks as list item URIs in AT Protocol lists.

Each write creates a Bluesky list item whose subject DID is derived from the
encoded chunk (base32-shortened). The chunk is stored as the list description,
keyed by a token embedded in the list's name.

Since AT Protocol list items only hold a subject DID and can't carry arbitrary
text, this adapter maintains an in-memory registry for round-trips and uses the
list's description field for the actual chunk payload.

Requires: aiohttp, Bluesky handle (e.g. user.bsky.social), app password.
"""

from __future__ import annotations

import base64
import json
import time
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bluesky-list"
_API_DOCS_URL  = "https://docs.bsky.app/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_PDS = "https://bsky.social"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BlueskyListAdapter(Adapter):
    """Stores chunks in Bluesky list descriptions via AT Protocol."""

    def __init__(self, *, handle: str = "", app_password: str = "",
                 pds_url: str = _PDS) -> None:
        self._handle = handle
        self._password = app_password
        self._pds = pds_url.rstrip("/")
        self._session = None
        self._jwt: str | None = None
        self._did: str | None = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Content-Type": "application/json"}
            )
        return self._session

    async def _login(self) -> None:
        session = await self._get_session()
        async with session.post(
            f"{self._pds}/xrpc/com.atproto.server.createSession",
            json={"identifier": self._handle, "password": self._password},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        self._jwt = data["accessJwt"]
        self._did = data["did"]

    async def _auth_headers(self) -> dict:
        if not self._jwt:
            await self._login()
        return {"Authorization": f"Bearer {self._jwt}"}

    async def _create_list(self, token: str, manifest_id: str,
                            encoded_chunk: str) -> str:
        session = await self._get_session()
        headers = await self._auth_headers()
        record = {
            "$type": "app.bsky.graph.list",
            "purpose": "app.bsky.graph.defs#curatelist",
            "name": f"picard:{manifest_id}:{token}",
            "description": encoded_chunk,
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        async with session.post(
            f"{self._pds}/xrpc/com.atproto.repo.createRecord",
            json={
                "repo": self._did,
                "collection": "app.bsky.graph.list",
                "record": record,
            },
            headers=headers,
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["uri"]

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=3000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "bluesky-handle,app-password",
                  "substrate": "bluesky-list"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        list_uri = await self._create_list(token, manifest_id, encoded_chunk)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "list_uri": list_uri,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        headers = await self._auth_headers()
        parts = loc["list_uri"].split("/")
        rkey = parts[-1]
        async with session.get(
            f"{self._pds}/xrpc/com.atproto.repo.getRecord",
            params={"repo": self._did, "collection": "app.bsky.graph.list",
                    "rkey": rkey},
            headers=headers,
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("value", {}).get("description", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            headers = await self._auth_headers()
            parts = loc["list_uri"].split("/")
            rkey = parts[-1]
            async with session.post(
                f"{self._pds}/xrpc/com.atproto.repo.deleteRecord",
                json={"repo": self._did, "collection": "app.bsky.graph.list",
                      "rkey": rkey},
                headers=headers,
            ) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            headers = await self._auth_headers()
            cursor = None
            while True:
                params: dict = {"repo": self._did,
                                "collection": "app.bsky.graph.list",
                                "limit": "100"}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(
                    f"{self._pds}/xrpc/com.atproto.repo.listRecords",
                    params=params,
                    headers=headers,
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                records = data.get("records", [])
                if not records:
                    break
                for r in records:
                    val = r.get("value", {})
                    name = val.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        uri = r["uri"]
                        if uri not in seen:
                            seen.add(uri)
                            chunk = val.get("description", "")
                            self._reg[tok] = chunk
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok,
                                                      "list_uri": uri,
                                                      "manifest": manifest_id}),
                            ))
                cursor = data.get("cursor")
                if not cursor:
                    break
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": tok, "list_uri": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._handle or not self._password:
            return False
        try:
            await self._login()
            return bool(self._jwt)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
