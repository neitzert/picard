"""DeviantArt adapter -- stores chunks in deviation description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "deviantart-description"
_API_BASE = "https://www.deviantart.com/api/v1/oauth2"
_AUTH_URL      = "https://www.deviantart.com/oauth2/token"
_API_DOCS_URL  = "https://www.deviantart.com/developers/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class DeviantArtDescriptionAdapter(Adapter):
    def __init__(self, client_id: str = "", client_secret: str = "", refresh_token: str = "", max_chunk_bytes: int = 5000) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._max = max_chunk_bytes
        self._access_token: str | None = None
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def _auth(self) -> str:
        if self._access_token:
            return self._access_token
        s = await self._sess()
        async with s.post(_AUTH_URL, data={"grant_type": "refresh_token", "client_id": self._client_id, "client_secret": self._client_secret, "refresh_token": self._refresh_token}) as r:
            r.raise_for_status()
            data = await r.json()
        self._access_token = data["access_token"]
        return self._access_token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "deviantart-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        access = await self._auth()
        s = await self._sess()
        async with s.post(f"{_API_BASE}/deviation/post", data={"access_token": access, "title": f"picard-{token}", "body": {"type": "text", "html": f"<p>{encoded_chunk}</p>"}, "is_mature": False, "display_resolution": 0, "maturity_level": "strict", "license_options": {"creative_commons": False}}) as r:
            r.raise_for_status()
            data = await r.json()
            deviationid = data.get("deviationid", token)
        self._cache[deviationid] = encoded_chunk
        loc = json.dumps({"deviationid": deviationid})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        did = loc.get("deviationid", "")
        if did in self._cache:
            return self._cache[did]
        raise KeyError(f"chunk not in cache: {did}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        did = loc.get("deviationid", "")
        return self._cache.pop(did, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for did, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"deviationid": did})))
        return refs

    async def health_check(self) -> bool:
        try:
            await self._auth()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
