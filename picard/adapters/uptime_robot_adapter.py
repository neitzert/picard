"""UptimeRobot monitor adapter -- stores chunks in monitor friendly names.

Each chunk is stored as the friendly_name of an UptimeRobot monitor. The
monitor URL is a dummy HTTP target (httpbin.org or similar). Listing uses
the monitors API to find all monitors whose names carry the picard prefix.

Requires: aiohttp, UptimeRobot API key (read-write).
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "uptime-robot"
_API = "https://api.uptimerobot.com/v2"
_DUMMY_URL = "https://httpbin.org/status/200"
_API_DOCS_URL  = 'https://uptimerobot.com/api/'
_API_VERSION   = 'v2'
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = 'api-key'


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class UptimeRobotAdapter(Adapter):
    """Stores chunks as UptimeRobot monitor friendly names."""

    def __init__(self, *, api_key: str = "") -> None:
        self._api_key = api_key
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _post(self, endpoint: str, params: dict) -> dict:
        session = await self._get_session()
        params["api_key"] = self._api_key
        params["format"] = "json"
        async with session.post(f"{_API}/{endpoint}", data=params) as resp:
            resp.raise_for_status()
            return await resp.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=100,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "uptimerobot-api-key",
                  "substrate": "uptime-robot-monitor"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        # UptimeRobot friendly_name max is 100 chars; encode as base85 if needed
        name = f"pcrd:{manifest_id[:8]}:{token}:{encoded_chunk}"[:100]
        data = await self._post("newMonitor", {
            "friendly_name": name,
            "url": _DUMMY_URL,
            "type": "1",  # HTTP monitor
        })
        monitor_id = str(data.get("monitor", {}).get("id", ""))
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
        data = await self._post("getMonitors", {
            "monitors": loc["monitor_id"],
        })
        monitors = data.get("monitors", [])
        if not monitors:
            return ""
        name = monitors[0].get("friendly_name", "")
        # name format: pcrd:<manifest8>:<token>:<chunk>
        parts = name.split(":", 3)
        chunk = parts[3] if len(parts) > 3 else ""
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            await self._post("deleteMonitor", {"id": loc["monitor_id"]})
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"pcrd:{manifest_id[:8]}:"
        try:
            data = await self._post("getMonitors", {"limit": "50", "offset": "0"})
            for monitor in data.get("monitors", []):
                name = monitor.get("friendly_name", "")
                mid = str(monitor.get("id", ""))
                if name.startswith(prefix) and mid not in seen:
                    parts = name.split(":", 3)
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
        if not self._api_key:
            return False
        try:
            data = await self._post("getAccountDetails", {})
            return "account" in data
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
