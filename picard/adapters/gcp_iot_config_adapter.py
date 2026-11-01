"""Google Cloud IoT Core device config adapter -- stores chunks as device config.

Encodes chunk as base64 binaryData in the device config via the Cloud IoT Core
REST API. Each write creates a new config version. Requires a GCP service account
with Cloud IoT Core device controller role.
"""
from __future__ import annotations

import base64
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gcp-iot-config"
_API_DOCS_URL  = "https://cloud.google.com/apis/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:25fd38fadb2311d3"
_AUTH_TYPE     = "oauth2"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GcpIotConfigAdapter(Adapter):

    def __init__(
        self,
        *,
        project_id: str = "",
        location: str = "us-central1",
        registry_id: str = "picard",
        device_id: str = "picard-store",
        service_account_json: str = "",
    ) -> None:
        self._project = project_id
        self._location = location
        self._registry = registry_id
        self._device = device_id
        self._sa_json = service_account_json
        self._reg: dict[str, str] = {}
        self._device_path = (
            f"projects/{project_id}/locations/{location}"
            f"/registries/{registry_id}/devices/{device_id}"
        )

    def _auth_headers(self) -> dict:
        if self._sa_json:
            import google.oauth2.service_account as sa
            import google.auth.transport.requests as gtr
            creds = sa.Credentials.from_service_account_info(
                json.loads(self._sa_json),
                scopes=["https://www.googleapis.com/auth/cloudiot"],
            )
            req = gtr.Request()
            creds.refresh(req)
            return {"Authorization": f"Bearer {creds.token}"}
        return {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "gcp-iot-config", "cloud": "gcp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk
        payload = json.dumps({"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id})
        b64 = base64.b64encode(payload.encode()).decode()
        url = f"https://cloudiot.googleapis.com/v1/{self._device_path}:modifyCloudToDeviceConfig"
        body = {"binaryData": b64}
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._auth_headers()) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        url = f"https://cloudiot.googleapis.com/v1/{self._device_path}/configVersions?numVersions=10"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._auth_headers()) as r:
                r.raise_for_status()
                data = await r.json()
        for ver in data.get("deviceConfigs", []):
            raw = base64.b64decode(ver.get("binaryData", "")).decode()
            obj = json.loads(raw)
            if obj.get("token") == token:
                self._reg[token] = obj["chunk"]
                return obj["chunk"]
        raise KeyError(f"chunk {token} not found in device config versions")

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
        if not self._project:
            return False
        try:
            import aiohttp
            url = f"https://cloudiot.googleapis.com/v1/{self._device_path}"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._auth_headers()) as r:
                    return r.status < 500
        except Exception:
            return False
