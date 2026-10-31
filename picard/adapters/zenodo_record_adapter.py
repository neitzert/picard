"""Zenodo record adapter -- stores chunks as Zenodo deposit metadata."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "zenodo-record"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class ZenodoRecordAdapter(Adapter):
    def __init__(self, *, access_token: str = "", sandbox: bool = True) -> None:
        self._token = access_token
        host = "sandbox.zenodo.org" if sandbox else "zenodo.org"
        self._base = f"https://{host}/api"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=500_000,
                              persistent=True, ordered=False,
                              tags={"substrate": "zenodo-deposit", "category": "academic"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest = _manifest_from(encoded_chunk)
        s = await self._sess()
        # Create empty deposit
        async with s.post(f"{self._base}/deposit/depositions",
                          params={"access_token": self._token},
                          json={}) as r:
            r.raise_for_status()
            dep = await r.json()
        dep_id = str(dep["id"])
        # Set metadata using description field
        metadata = {"metadata": {"title": f"picard-{token}",
                                 "upload_type": "other",
                                 "description": encoded_chunk,
                                 "creators": [{"name": "picard"}],
                                 "keywords": [f"picard-{manifest}"]}}
        async with s.put(f"{self._base}/deposit/depositions/{dep_id}",
                         params={"access_token": self._token},
                         json=metadata) as r:
            r.raise_for_status()
        self._reg[token] = (dep_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "dep_id": dep_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        s = await self._sess()
        async with s.get(f"{self._base}/deposit/depositions/{loc['dep_id']}",
                         params={"access_token": self._token}) as r:
            r.raise_for_status()
            data = await r.json()
        return data["metadata"].get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        s = await self._sess()
        async with s.delete(f"{self._base}/deposit/depositions/{loc['dep_id']}",
                            params={"access_token": self._token}) as r:
            return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "dep_id": did}))
                for t, (did, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/deposit/depositions",
                             params={"access_token": self._token}) as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
