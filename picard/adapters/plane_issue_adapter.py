"""Plane issue adapter -- stores chunks as Plane project issues.

Plane is open source and self-hostable. Requires: aiohttp, API key, workspace slug, project ID.
"""
from __future__ import annotations

import html
import json
import re
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "plane-issue"
_DEFAULT_BASE = "https://api.plane.so/api/v1"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _strip_html(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


class PlaneIssueAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        workspace_slug: str = "",
        project_id: str = "",
        base_url: str = _DEFAULT_BASE,
    ) -> None:
        self._api_key = api_key
        self._workspace_slug = workspace_slug
        self._project_id = project_id
        self._base_url = base_url.rstrip("/")
        self._reg: dict[str, str] = {}
        self._session = None

    def _issues_url(self) -> str:
        return (
            f"{self._base_url}/workspaces/{self._workspace_slug}"
            f"/projects/{self._project_id}/issues/"
        )

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "X-API-Key": self._api_key,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,plane-api-key", "substrate": "plane-issue-description",
                  "self-hostable": "true"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._issues_url(), json={
            "name": f"picard:{manifest_id}:{token}",
            "description_html": f"<p>{encoded_chunk}</p>",
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        issue_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "issue_id": issue_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._issues_url()}{loc['issue_id']}/") as resp:
            resp.raise_for_status()
            data = await resp.json()
        raw = data.get("description_stripped") or _strip_html(data.get("description_html", ""))
        chunk = raw.strip()
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._issues_url()}{loc['issue_id']}/") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            cursor = None
            while True:
                params: dict = {"search": f"picard:{manifest_id}"}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(self._issues_url(), params=params) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                results = data.get("results", data if isinstance(data, list) else [])
                for issue in results:
                    name = issue.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "issue_id": issue["id"],
                                                      "manifest": manifest_id}),
                            ))
                cursor = data.get("next_cursor") if isinstance(data, dict) else None
                if not cursor:
                    break
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "issue_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key or not self._workspace_slug:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/users/me/") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
