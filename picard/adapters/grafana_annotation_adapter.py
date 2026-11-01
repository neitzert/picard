"""Grafana annotation adapter -- stores chunks as dashboard annotations.

Encodes the chunk in the annotation text field, with picard-specific tags
for discovery. Distinct from grafana-dashboard which manages dashboard JSON.

Requires: aiohttp, Grafana URL, API key (service account token).
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "grafana-annotation"
_API_DOCS_URL  = "https://grafana.com/docs/grafana/latest/developers/http_api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cc9e8abc8333f49c"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GrafanaAnnotationAdapter(Adapter):

    def __init__(
        self,
        *,
        grafana_url: str = "",
        api_key: str = "",
        dashboard_uid: str = "",
    ) -> None:
        self._grafana_url = grafana_url.rstrip("/")
        self._api_key = api_key
        self._dashboard_uid = dashboard_uid
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"requires": "aiohttp,grafana-api-key", "substrate": "grafana-annotation"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        body: dict = {
            "text": encoded_chunk,
            "tags": ["picard", f"token:{token}", f"manifest:{manifest_id}"],
        }
        if self._dashboard_uid:
            body["dashboardUID"] = self._dashboard_uid
        async with session.post(f"{self._grafana_url}/api/annotations", json=body) as resp:
            resp.raise_for_status()
            data = await resp.json()
        annotation_id = str(data.get("id", ""))
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "annotation_id": annotation_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._grafana_url}/api/annotations",
            params={"tags": f"token:{loc['token']}", "limit": 1},
        ) as resp:
            resp.raise_for_status()
            annotations = await resp.json()
        if not annotations:
            raise KeyError(f"annotation not found for token {loc['token']!r}")
        chunk = annotations[0].get("text", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        ann_id = loc.get("annotation_id")
        if not ann_id:
            return False
        session = await self._get_session()
        async with session.delete(f"{self._grafana_url}/api/annotations/{ann_id}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._grafana_url}/api/annotations",
                params={"tags": f"manifest:{manifest_id}", "limit": 1000},
            ) as resp:
                if resp.status == 200:
                    annotations = await resp.json()
                    for ann in annotations:
                        tags = ann.get("tags", [])
                        token_tag = next((t for t in tags if t.startswith("token:")), None)
                        if token_tag:
                            tok = token_tag[len("token:"):]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({
                                        "token": tok,
                                        "annotation_id": str(ann.get("id", "")),
                                        "manifest": manifest_id,
                                    }),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "annotation_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._grafana_url or not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._grafana_url}/api/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
