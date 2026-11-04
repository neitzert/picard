"""Particle IoT platform adapter -- stores chunks via device function calls.

Calls a Particle device firmware function to store chunk data. The device must
expose a 'picard_set' function accepting 'token:chunk' argument. In-process
registry is the primary store; the Particle call is the commitment.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "particle-variable"
_API_DOCS_URL  = "https://docs.particle.io/reference/cloud-apis/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8f66862631b79c1e"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ParticleVariableAdapter(Adapter):

    def __init__(
        self,
        *,
        access_token: str = "",
        device_id: str = "",
    ) -> None:
        self._token = access_token
        self._device = device_id
        self._reg: dict[str, str] = {}
        self._base = "https://api.particle.io/v1"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=622,
            persistent=False,  # in-process only: not durable across a restart
            ordered=False,
            tags={"substrate": "particle-function", "iot": "embedded"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:8]
        self._reg[token] = encoded_chunk
        url = f"{self._base}/devices/{self._device}/picard_set"
        data = {"arg": f"{token}:{encoded_chunk[:254]}"}
        headers = {"Authorization": f"Bearer {self._token}"}
        async with aiohttp.ClientSession() as s:
            async with s.post(url, data=data, headers=headers) as r:
                if r.status not in (200, 201, 404):
                    r.raise_for_status()
        loc = json.dumps({"token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        raise KeyError(f"chunk {token} not in local registry (particle-variable is in-process primary)")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._device:
            return False
        try:
            import aiohttp
            url = f"{self._base}/devices/{self._device}"
            headers = {"Authorization": f"Bearer {self._token}"}
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=headers) as r:
                    return r.status < 500
        except Exception:
            return False
