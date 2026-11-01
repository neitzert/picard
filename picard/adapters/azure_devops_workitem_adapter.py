"""Azure DevOps work item adapter -- stores chunks as Task work item descriptions.

Requires: aiohttp, a Personal Access Token (PAT), organization name, project name.
"""
from __future__ import annotations

import base64
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "azure-devops-workitem"
_API_VER = "api-version=7.1"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/work-items"
_API_VERSION   = "7.1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1de591aa726a4304"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AzureDevopsWorkitemAdapter(Adapter):

    def __init__(self, *, pat: str = "", org: str = "", project: str = "") -> None:
        self._pat = pat
        self._org = org
        self._project = project
        self._reg: dict[str, str] = {}
        self._session = None

    def _base(self) -> str:
        return f"https://dev.azure.com/{self._org}/{self._project}/_apis"

    def _org_base(self) -> str:
        return f"https://dev.azure.com/{self._org}/_apis"

    def _auth_header(self) -> str:
        creds = base64.b64encode(f":{self._pat}".encode()).decode()
        return f"Basic {creds}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._auth_header(),
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,azure-devops-pat", "substrate": "azure-devops-workitem"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{self._base()}/wit/workitems/$Task?{_API_VER}",
            headers={"Content-Type": "application/json-patch+json"},
            json=[
                {"op": "add", "path": "/fields/System.Title",
                 "value": f"picard:{manifest_id}:{token}"},
                {"op": "add", "path": "/fields/System.Description", "value": encoded_chunk},
            ],
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        item_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "item_id": item_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._org_base()}/wit/workitems/{loc['item_id']}",
            params={"fields": "System.Description", _API_VER: None},
            headers={"Accept": "application/json"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("fields", {}).get("System.Description", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{self._org_base()}/wit/workitems/{loc['item_id']}?{_API_VER}&destroy=true",
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            wiql = f"SELECT [System.Id] FROM WorkItems WHERE [System.Title] CONTAINS 'picard:{manifest_id}:'"
            async with session.post(
                f"{self._base()}/wit/wiql?{_API_VER}",
                json={"query": wiql},
                headers={"Content-Type": "application/json"},
            ) as resp:
                if resp.status != 200:
                    return refs
                wiql_data = await resp.json()
            ids = [str(wi["id"]) for wi in wiql_data.get("workItems", [])]
            if not ids:
                return refs
            ids_param = ",".join(ids[:200])
            async with session.get(
                f"{self._org_base()}/wit/workitems?ids={ids_param}&fields=System.Id,System.Title&{_API_VER}",
            ) as resp:
                if resp.status != 200:
                    return refs
                items_data = await resp.json()
            for item in items_data.get("value", []):
                title = item.get("fields", {}).get("System.Title", "")
                if title.startswith(prefix):
                    tok = title[len(prefix):]
                    if tok not in seen:
                        seen.add(tok)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"token": tok, "item_id": item["id"],
                                                  "manifest": manifest_id}),
                        ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "item_id": 0, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._pat or not self._org:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                f"https://dev.azure.com/{self._org}/_apis/projects?{_API_VER}",
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
