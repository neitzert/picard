"""ThingsBoard telemetry adapter -- stores chunks as device attributes.

Uses ThingsBoard REST API to write chunks as client-side device attributes.
Each chunk is keyed as picard_chunk_{token} in the device's attributes.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "thingsboard-telemetry"

_API_DOCS_URL  = "https://thingsboard.io/docs/reference/rest-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ThingsboardTelemetryAdapter(Adapter):

    def __init__(
        self,
        *,
        url: str = "http://localhost:8080",
        access_token: str = "",
    ) -> None:
        self._url = url.rstrip("/")
        self._token = access_token
        self._reg: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "thingsboard-attributes", "iot": "platform"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk
        attrs = {
            f"picard_chunk_{token}": encoded_chunk,
            f"picard_manifest_{token}": manifest_id,
        }
        url = f"{self._url}/api/v1/{self._token}/attributes"
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=attrs) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        url = f"{self._url}/api/v1/{self._token}/attributes"
        params = {"clientKeys": f"picard_chunk_{token}"}
        async with aiohttp.ClientSession() as s:
            async with s.get(url, params=params) as r:
                r.raise_for_status()
                data = await r.json()
        chunk = data["client"][f"picard_chunk_{token}"]
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        self._reg.pop(token, None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            import aiohttp
            url = f"{self._url}/api/v1/{self._token}/attributes"
            async with aiohttp.ClientSession() as s:
                async with s.get(url) as r:
                    return r.status < 500
        except Exception:
            return False
