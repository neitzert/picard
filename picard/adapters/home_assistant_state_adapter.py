"""home-assistant-state adapter -- stores chunks in Home Assistant entity state attributes.

Requires: aiohttp
Credentials: HA_TOKEN, HA_HOST
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "home-assistant-state"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HomeAssistantStateAdapter(Adapter):
    """Store chunks in Home Assistant entity state attributes via REST API."""

    def __init__(
        self,
        *,
        token: str = "",
        host: str = "",
    ) -> None:
        self._token = token or os.getenv("HA_TOKEN", "")
        self._host = (host or os.getenv("HA_HOST", "localhost:8123")).rstrip("/")

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def _entity_id(self, chunk_key: str) -> str:
        safe = chunk_key.replace("-", "_").replace(":", "_")[:50]
        return f"sensor.picard_{safe}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=16 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "home-assistant", "type": "iot"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_key = (
            f"{manifest_id}_{uuid.uuid4().hex[:12]}"
            if manifest_id
            else uuid.uuid4().hex[:16]
        )
        entity_id = self._entity_id(chunk_key)
        url = f"http://{self._host}/api/states/{entity_id}"
        body = {
            "state": "stored",
            "attributes": {
                "picard_chunk": encoded_chunk,
                "manifest_id": manifest_id,
                "chunk_key": chunk_key,
            },
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=body, headers=self._headers()) as resp:
                resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"entity_id": entity_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        entity_id = json.loads(ref.location)["entity_id"]
        url = f"http://{self._host}/api/states/{entity_id}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                resp.raise_for_status()
                data = await resp.json()
        attrs = data.get("attributes", {})
        chunk = attrs.get("picard_chunk")
        if chunk is None:
            raise KeyError(f"no picard_chunk attribute on {entity_id}")
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        entity_id = json.loads(ref.location)["entity_id"]
        url = f"http://{self._host}/api/states/{entity_id}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(url, headers=self._headers()) as resp:
                    return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        url = f"http://{self._host}/api/states"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                if resp.status != 200:
                    return []
                states = await resp.json()
        refs = []
        for state in states:
            eid = state.get("entity_id", "")
            if not eid.startswith("sensor.picard_"):
                continue
            attrs = state.get("attributes", {})
            if attrs.get("manifest_id") == manifest_id:
                refs.append(
                    StoredChunkRef(adapter_name=_NAME, location=json.dumps({"entity_id": eid}))
                )
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"http://{self._host}/api/"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._headers()) as resp:
                    return resp.status == 200
        except Exception:
            return False
