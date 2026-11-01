"""Azure DevOps wiki adapter -- stores chunks as wiki pages.

Each chunk is stored as a wiki page at path picard/{manifest_id}/{token}.
Requires: aiohttp, a PAT, organization name, project name, wiki ID.
"""
from __future__ import annotations

import base64
import json
import uuid
from typing import Sequence
from urllib.parse import quote

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "azure-devops-wiki"
_API_VER = "api-version=7.1"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/rest/api/azure/devops/wiki"
_API_VERSION   = "7.1"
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


class AzureDevopsWikiAdapter(Adapter):

    def __init__(
        self,
        *,
        pat: str = "",
        org: str = "",
        project: str = "",
        wiki_id: str = "",
    ) -> None:
        self._pat = pat
        self._org = org
        self._project = project
        self._wiki_id = wiki_id
        self._reg: dict[str, str] = {}
        self._session = None

    def _base(self) -> str:
        return (
            f"https://dev.azure.com/{self._org}/{self._project}/_apis"
            f"/wiki/wikis/{self._wiki_id}/pages"
        )

    def _auth_header(self) -> str:
        creds = base64.b64encode(f":{self._pat}".encode()).decode()
        return f"Basic {creds}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._auth_header(),
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=524288,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,azure-devops-pat", "substrate": "azure-devops-wiki-page"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        path = f"picard/{manifest_id}/{token}"
        session = await self._get_session()
        async with session.put(
            f"{self._base()}?path={quote(path, safe='/')}&{_API_VER}",
            json={"content": encoded_chunk},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "path": path, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._base()}?path={quote(loc['path'], safe='/')}&includeContent=true&{_API_VER}",
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("content", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{self._base()}?path={quote(loc['path'], safe='/')}&{_API_VER}",
            headers={"If-Match": "*"},
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        parent_path = f"picard/{manifest_id}"
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base()}?path={quote(parent_path, safe='/')}&recursionLevel=oneLevel&{_API_VER}",
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for sub in data.get("subPages", []):
                        path = sub.get("path", "")
                        tok = path.rsplit("/", 1)[-1]
                        if tok and tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "path": path,
                                                      "manifest": manifest_id}),
                            ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token,
                                          "path": f"picard/{manifest_id}/{token}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._pat or not self._org:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base()}?{_API_VER}") as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
