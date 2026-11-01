"""Balena Cloud fleet environment variable adapter -- stores chunks as env vars.

Each chunk is stored as a fleet-level environment variable PICARD_{token} using
the Balena Cloud API v6. Variables are readable and persistent.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "balena-env-var"
_API_DOCS_URL  = "https://www.balena.io/docs/reference/api/overview/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BalenaEnvVarAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        fleet_id: int = 0,
        api_url: str = "https://api.balena-cloud.com",
    ) -> None:
        self._token = api_token
        self._fleet = fleet_id
        self._base = api_url.rstrip("/")
        self._id_map: dict[str, int] = {}

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "balena-env-var", "iot": "fleet"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        url = f"{self._base}/v6/application_config_variable"
        body = {
            "application": self._fleet,
            "name": f"PICARD_{token}",
            "value": encoded_chunk,
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        var_id = data.get("id", 0)
        self._id_map[token] = var_id
        loc = json.dumps({"token": token, "var_id": var_id, "manifest_id": manifest_id})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        var_id = loc.get("var_id") or self._id_map.get(loc["token"])
        url = f"{self._base}/v6/application_config_variable({var_id})"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        return data["d"][0]["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        var_id = loc.get("var_id") or self._id_map.pop(loc["token"], None)
        if not var_id:
            return False
        url = f"{self._base}/v6/application_config_variable({var_id})"
        async with aiohttp.ClientSession() as s:
            async with s.delete(url, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        url = f"{self._base}/v6/application_config_variable"
        params = {"$filter": f"application eq {self._fleet} and startswith(name,'PICARD_')"}
        async with aiohttp.ClientSession() as s:
            async with s.get(url, params=params, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        refs = []
        for var in data.get("d", []):
            chunk = var["value"]
            if _manifest_id_from_chunk(chunk) == manifest_id:
                token = var["name"].removeprefix("PICARD_")
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "var_id": var["id"]}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            import aiohttp
            url = f"{self._base}/v6/application({self._fleet})"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
