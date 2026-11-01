"""Prismic document adapter -- stores chunks via the Prismic Migration API.

EXPERIMENTAL: uses the Migration API, which is rate-limited and intended for
one-time migrations. Delete is a soft-clear (no public delete endpoint).

Requires: aiohttp, migration token, repository name, read access token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "prismic-document"
_MIGRATION_API = "https://migration.prismic.io"
_API_DOCS_URL  = "https://prismic.io/docs/rest-api"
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


class PrismicDocumentAdapter(Adapter):

    def __init__(
        self,
        *,
        migration_token: str = "",
        repo: str = "",
        access_token: str = "",
    ) -> None:
        self._migration_token = migration_token
        self._repo = repo
        self._access_token = access_token
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_migration_session(self):
        import aiohttp
        return aiohttp.ClientSession(headers={
            "Authorization": f"Bearer {self._migration_token}",
            "repository": self._repo,
            "Content-Type": "application/json",
            "x-prismic-migration-api": "true",
        })

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,prismic-migration-token", "substrate": "prismic-document",
                  "experimental": "true", "delete": "soft-clear"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        uid = f"picard-{token}"
        async with await self._get_migration_session() as mig:
            async with mig.put(f"{_MIGRATION_API}/documents", json={
                "uid": uid,
                "type": "picard_chunk",
                "lang": "en-us",
                "data": {"picard_data": [{"type": "paragraph", "text": encoded_chunk}]},
                "title": f"picard:{manifest_id}:{token}",
            }) as resp:
                resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "uid": uid, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        query_url = f"https://{self._repo}.cdn.prismic.io/api/v2/documents/search"
        params = {
            "q": f'[[at(document.uid,"{loc["uid"]}")]]',
            "access_token": self._access_token,
        }
        async with session.get(query_url, params=params) as resp:
            resp.raise_for_status()
            data = await resp.json()
        results = data.get("results", [])
        if not results:
            return ""
        rich_text = results[0].get("data", {}).get("picard_data", [])
        chunk = " ".join(block.get("text", "") for block in rich_text)
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        async with await self._get_migration_session() as mig:
            async with mig.put(f"{_MIGRATION_API}/documents", json={
                "uid": loc["uid"],
                "type": "picard_chunk",
                "lang": "en-us",
                "data": {"picard_data": [{"type": "paragraph", "text": ""}]},
                "title": "deleted",
            }) as resp:
                return resp.status in (200, 201, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            query_url = f"https://{self._repo}.cdn.prismic.io/api/v2/documents/search"
            page = 1
            while True:
                params: dict = {
                    "q": f'[[at(document.tags,["picard-{manifest_id}"])]]',
                    "access_token": self._access_token,
                    "page": str(page),
                    "pageSize": "100",
                }
                async with session.get(query_url, params=params) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for doc in data.get("results", []):
                    uid = doc.get("uid", "")
                    if uid.startswith("picard-"):
                        tok = uid[len("picard-"):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "uid": uid,
                                                      "manifest": manifest_id}),
                            ))
                total_pages = data.get("total_pages", 1)
                if page >= total_pages:
                    break
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "uid": f"picard-{token}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._repo:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                f"https://{self._repo}.cdn.prismic.io/api/v2",
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
