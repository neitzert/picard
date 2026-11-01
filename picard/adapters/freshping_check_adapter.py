"""Freshping check adapter -- stores chunks as Freshping check names.

Each chunk is written as the name of a Freshping uptime check. The check
URL is a dummy HTTP target. The name carries "pcrd:<manifest>:<token>:<chunk>"
for round-trip recovery.

Requires: aiohttp, Freshping API key (account token).
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "freshping-check"
_API           = "https://api.freshping.io/v1"
_API_DOCS_URL  = "https://apidocs.freshping.io/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f5bb94652d47d25e"
_AUTH_TYPE     = "none"
_DUMMY_URL = "https://httpbin.org/status/200"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class FreshpingCheckAdapter(Adapter):
    """Stores chunks in Freshping check name fields."""

    def __init__(self, *, api_key: str = "") -> None:
        self._api_key = api_key
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Token {self._api_key}",
                         "Content-Type": "application/json"}
            )
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=200,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "freshping-api-key",
                  "substrate": "freshping-check"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        name = f"pcrd:{manifest_id[:8]}:{token}:{encoded_chunk}"[:200]
        session = await self._get_session()
        async with session.post(
            f"{_API}/checks/",
            json={
                "name": name,
                "request_url": _DUMMY_URL,
                "check_type": "API",
                "check_period": 5,
            },
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        check_id = str(data["id"])
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "check_id": check_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_API}/checks/{loc['check_id']}/"
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        name = data.get("name", "")
        parts = name.split(":", 3)
        chunk = parts[3] if len(parts) > 3 else ""
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                f"{_API}/checks/{loc['check_id']}/"
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"pcrd:{manifest_id[:8]}:"
        try:
            session = await self._get_session()
            next_url: str | None = f"{_API}/checks/"
            while next_url:
                async with session.get(next_url) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for check in data.get("results", []):
                    name = check.get("name", "")
                    cid = str(check["id"])
                    if name.startswith(prefix) and cid not in seen:
                        parts = name.split(":", 3)
                        if len(parts) > 3:
                            tok = parts[2]
                            chunk = parts[3]
                            seen.add(cid)
                            self._reg[tok] = chunk
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok,
                                                      "check_id": cid,
                                                      "manifest": manifest_id}),
                            ))
                next_url = data.get("next")
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": tok, "check_id": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/checks/?limit=1") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
