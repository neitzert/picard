"""Better Stack (Uptime) monitor adapter -- stores chunks in monitor pronounce names.

Each chunk is written as the pronunciation_name (or url_path) field of a
Better Stack uptime monitor. The monitor name carries a picard token prefix.

Requires: aiohttp, Better Stack API token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "betterstack-monitor"
_API           = "https://uptime.betterstack.com/api/v2"
_API_DOCS_URL  = "https://betterstack.com/docs/uptime/api/getting-started-with-the-uptime-api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_DUMMY_URL = "https://httpbin.org/status/200"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BetterStackMonitorAdapter(Adapter):
    """Stores chunks in Better Stack uptime monitor name fields."""

    def __init__(self, *, api_token: str = "") -> None:
        self._token = api_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}",
                         "Content-Type": "application/json"}
            )
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=255,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "betterstack-api-token",
                  "substrate": "betterstack-monitor"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        pronounceable = f"pcrd-{manifest_id[:8]}-{token}-{encoded_chunk}"[:255]
        session = await self._get_session()
        async with session.post(
            f"{_API}/monitors",
            json={
                "monitor_type": "status",
                "url": _DUMMY_URL,
                "pronounceable_name": pronounceable,
            },
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        monitor_id = str(data["data"]["id"])
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "monitor_id": monitor_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_API}/monitors/{loc['monitor_id']}"
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        name = data["data"]["attributes"].get("pronounceable_name", "")
        parts = name.split("-", 3)
        chunk = parts[3] if len(parts) > 3 else ""
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                f"{_API}/monitors/{loc['monitor_id']}"
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"pcrd-{manifest_id[:8]}-"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    f"{_API}/monitors",
                    params={"per_page": "50", "page": str(page)},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                monitors = data.get("data", [])
                if not monitors:
                    break
                for m in monitors:
                    attrs = m.get("attributes", {})
                    name = attrs.get("pronounceable_name", "")
                    mid = str(m["id"])
                    if name.startswith(prefix) and mid not in seen:
                        parts = name.split("-", 3)
                        if len(parts) > 3:
                            tok = parts[2]
                            chunk = parts[3]
                            seen.add(mid)
                            self._reg[tok] = chunk
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok,
                                                      "monitor_id": mid,
                                                      "manifest": manifest_id}),
                            ))
                if not data.get("pagination", {}).get("next"):
                    break
                page += 1
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": tok, "monitor_id": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/monitors?per_page=1") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
