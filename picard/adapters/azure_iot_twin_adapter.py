"""Azure IoT Hub Device Twin adapter -- stores chunks in twin desired properties.

Uses the Azure IoT Hub REST API (not azure-iot-hub SDK) via aiohttp to read/write
device twin desired properties. Each chunk occupies a picard_{token} key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "azure-iot-twin"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/rest/api/iothub/device/get-twin"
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


class AzureIotTwinAdapter(Adapter):

    def __init__(
        self,
        *,
        hub_name: str = "",
        device_id: str = "picard-store",
        sas_token: str = "",
    ) -> None:
        self._hub = hub_name
        self._device = device_id
        self._sas = sas_token
        self._base = f"https://{hub_name}.azure-devices.net" if hub_name else ""
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict:
        return {
            "Authorization": self._sas,
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            tags={"substrate": "azure-iot-twin", "cloud": "azure"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk
        url = f"{self._base}/twins/{self._device}?api-version=2021-04-12"
        patch = {
            "properties": {
                "desired": {
                    f"picard_{token}": encoded_chunk,
                    f"picard_manifest_{token}": manifest_id,
                }
            }
        }
        async with aiohttp.ClientSession() as s:
            async with s.patch(url, json=patch, headers=self._headers()) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token, "device": self._device})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        url = f"{self._base}/twins/{loc['device']}?api-version=2021-04-12"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        chunk = data["properties"]["desired"][f"picard_{token}"]
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        token = loc["token"]
        self._reg.pop(token, None)
        url = f"{self._base}/twins/{loc['device']}?api-version=2021-04-12"
        patch = {
            "properties": {
                "desired": {
                    f"picard_{token}": None,
                    f"picard_manifest_{token}": None,
                }
            }
        }
        async with aiohttp.ClientSession() as s:
            async with s.patch(url, json=patch, headers=self._headers()) as r:
                r.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                loc = json.dumps({"token": token, "device": self._device})
                refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return refs

    async def health_check(self) -> bool:
        if not self._hub or not self._sas:
            return False
        try:
            import aiohttp
            url = f"{self._base}/twins/{self._device}?api-version=2021-04-12"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
