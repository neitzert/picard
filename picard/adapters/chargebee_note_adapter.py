"""Chargebee note adapter -- stores chunks in customer notes."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "chargebee-note"
_API_DOCS_URL  = "https://apidocs.chargebee.com/docs/api"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1b2c9e71ddd0accc"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ChargebeeNoteAdapter(Adapter):
    """Stores chunks in Chargebee customer notes via the Chargebee REST API."""

    def __init__(self, *, api_key: str = "", site: str = "") -> None:
        self._api_key = api_key or os.getenv("CHARGEBEE_API_KEY", "")
        self._site = site or os.getenv("CHARGEBEE_SITE", "")
        self._session = None
        self._reg: dict[str, str] = {}

    @property
    def _base_url(self) -> str:
        return f"https://{self._site}.chargebee.com/api/v2"

    def _auth(self):
        import aiohttp
        return aiohttp.BasicAuth(self._api_key, "")

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                auth=self._auth(),
                headers={"Accept": "application/json"},
            )
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp", "substrate": "chargebee"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        customer_id = f"picard-{token}"
        customer_payload = {
            "id": customer_id,
            "email": f"picard-{token}@example.com",
        }
        async with session.post(f"{self._base_url}/customers",
                                data=customer_payload) as resp:
            resp.raise_for_status()
        note_payload = {
            "entity_type": "customer",
            "entity_id": customer_id,
            "note": encoded_chunk,
        }
        async with session.post(f"{self._base_url}/notes",
                                data=note_payload) as resp:
            resp.raise_for_status()
            note_data = await resp.json()
        note_id = str(note_data.get("note", {}).get("id", token))
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "customer_id": customer_id,
                                 "note_id": note_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        params = {"entity_type[is]": "customer",
                  "entity_id[is]": loc["customer_id"]}
        async with session.get(f"{self._base_url}/notes",
                               params=params) as resp:
            resp.raise_for_status()
            body = await resp.json()
        chunk = ""
        for entry in body.get("list", []):
            note = entry.get("note", {})
            if str(note.get("id")) == loc["note_id"]:
                chunk = note.get("note", "")
                break
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{self._base_url}/customers/{loc['customer_id']}") as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        offset = None
        while True:
            params: dict = {"limit": 100}
            if offset:
                params["offset"] = offset
            async with session.get(f"{self._base_url}/customers",
                                   params=params) as resp:
                resp.raise_for_status()
                body = await resp.json()
            for entry in body.get("list", []):
                customer = entry.get("customer", {})
                cid = customer.get("id", "")
                if not cid.startswith("picard-"):
                    continue
                token = cid[len("picard-"):]
                note_params = {"entity_type[is]": "customer",
                               "entity_id[is]": cid}
                async with session.get(f"{self._base_url}/notes",
                                       params=note_params) as r2:
                    if r2.status != 200:
                        continue
                    nb = await r2.json()
                for nentry in nb.get("list", []):
                    note = nentry.get("note", {})
                    chunk = note.get("note", "")
                    if _manifest_id_from_chunk(chunk) == manifest_id:
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps(
                                {"token": token,
                                 "customer_id": cid,
                                 "note_id": str(note.get("id", "")),
                                 "manifest": manifest_id}),
                        ))
            offset = body.get("next_offset")
            if not offset:
                break
        return refs

    async def health_check(self) -> bool:
        if not (self._api_key and self._site):
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/customers",
                                   params={"limit": 1}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
