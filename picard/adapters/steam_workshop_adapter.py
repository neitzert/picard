"""Steam Workshop adapter -- stores chunks in Workshop item descriptions.

CAUTION: live testing disabled per policy (Steam ToS prohibits automated posting).
Tests use mocks only. health_check always returns False.

Requires: aiohttp, Steam Web API key, app_id, user_steamid.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "steam-workshop"
_BASE = "https://api.steampowered.com"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SteamWorkshopAdapter(Adapter):
    """Stores chunks in Steam Workshop item description fields.

    Implementation is complete but live testing is disabled.
    """

    def __init__(self, *, api_key: str = "", app_id: str = "",
                 user_steamid: str = "") -> None:
        self._api_key = api_key
        self._app_id = app_id
        self._user_steamid = user_steamid
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=8192, persistent=True, ordered=False,
            rate_limit_per_min=5,
            tags={"requires": "steam-api-key,app-id,user-steamid",
                  "substrate": "steam-workshop-description",
                  "live-testing": "disabled"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/ISteamRemoteStorage/CreatePublishedFile/v1/",
            data={"key": self._api_key,
                  "appid": self._app_id,
                  "title": f"picard-{token}",
                  "file_description": encoded_chunk,
                  "visibility": 3,
                  "tags[0]": f"picard_{manifest_id}"},
        ) as resp:
            resp.raise_for_status()
            result = await resp.json()
            published_file_id = result.get("response", {}).get("publishedfileid", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token,
                                                    "file_id": published_file_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/ISteamRemoteStorage/GetPublishedFileDetails/v1/",
            data={"itemcount": 1, "publishedfileids[0]": loc["file_id"]},
        ) as resp:
            resp.raise_for_status()
            result = await resp.json()
            files = result.get("response", {}).get("publishedfiledetails", [])
            chunk = files[0].get("file_description", "") if files else ""
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.post(
                f"{_BASE}/ISteamRemoteStorage/DeletePublishedFile/v1/",
                data={"key": self._api_key, "publishedfileid": loc["file_id"]},
            ) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.post(
                f"{_BASE}/IPublishedFileService/GetUserFiles/v1/",
                data={"key": self._api_key, "steamid": self._user_steamid,
                      "appid": self._app_id, "requiredtags": f"picard_{manifest_id}",
                      "numperpage": 50},
            ) as resp:
                if resp.status != 200:
                    return refs
                files = (await resp.json()).get("response", {}).get("publishedfiledetails", [])
            for f in files:
                desc = f.get("file_description", "")
                if _extract_manifest(desc) == manifest_id:
                    title = f.get("title", "picard-")
                    tok = title[len("picard-"):] if title.startswith("picard-") else f.get("publishedfileid", "")
                    self._reg[tok] = desc
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok,
                                              "file_id": f.get("publishedfileid", ""),
                                              "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
