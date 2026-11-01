"""Salesforce custom object adapter -- stores chunks in Picard_Chunk__c records.

Each write_chunk creates a record via the Salesforce REST API.
list_chunks queries by Manifest_Id__c via SOQL.

Requires: aiohttp, Salesforce access token and instance URL.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "salesforce-field"
_API_DOCS_URL  = "https://developer.salesforce.com/docs/apis/"
_API_VERSION   = "v60.0"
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


class SalesforceFieldAdapter(Adapter):

    def __init__(self, *, instance_url: str = "", access_token: str = "") -> None:
        self._instance_url = instance_url.rstrip("/")
        self._access_token = access_token
        self._session = None

    async def _session_(self):
        if self._session is None:
            import aiohttp
            headers = {"Content-Type": "application/json"}
            if self._access_token:
                headers["Authorization"] = f"Bearer {self._access_token}"
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={"requires": "aiohttp,salesforce-access-token", "substrate": "salesforce-sobject"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._session_()
        url = f"{self._instance_url}/services/data/v58.0/sobjects/Picard_Chunk__c/"
        payload = {
            "Token__c": token,
            "Chunk__c": encoded_chunk,
            "Manifest_Id__c": manifest_id,
        }
        async with session.post(url, json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
            record_id = data["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": record_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._session_()
        url = f"{self._instance_url}/services/data/v58.0/sobjects/Picard_Chunk__c/{loc['id']}"
        async with session.get(url) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["Chunk__c"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._session_()
        url = f"{self._instance_url}/services/data/v58.0/sobjects/Picard_Chunk__c/{loc['id']}"
        async with session.delete(url) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._session_()
        soql = f"SELECT Id,Token__c,Chunk__c FROM Picard_Chunk__c WHERE Manifest_Id__c='{manifest_id}'"
        url = f"{self._instance_url}/services/data/v58.0/query"
        async with session.get(url, params={"q": soql}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for rec in data.get("records", []):
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"id": rec["Id"], "token": rec.get("Token__c", "")}),
            ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._session_()
            url = f"{self._instance_url}/services/data/"
            async with session.get(url) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
