"""DocuSign envelope adapter -- stores chunks in envelope email_blurb."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "docusign-envelope"
_API_DOCS_URL  = "https://developers.docusign.com/docs/esign-rest-api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:efb58a7ae999c1af"
_AUTH_TYPE     = "none"
_DEMO_BASE = "https://demo.docusign.net/restapi/v2.1"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DocusignEnvelopeAdapter(Adapter):
    """Stores chunks in DocuSign envelope email_blurb field (demo environment)."""

    def __init__(self, *, access_token: str = "", account_id: str = "",
                 base_url: str = _DEMO_BASE) -> None:
        self._access_token = access_token or os.getenv("DOCUSIGN_ACCESS_TOKEN", "")
        self._account_id = account_id or os.getenv("DOCUSIGN_ACCOUNT_ID", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json",
             "Accept": "application/json"}
        if self._access_token:
            h["Authorization"] = f"Bearer {self._access_token}"
        return h

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp", "substrate": "docusign"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "emailSubject": f"picard:{token}",
            "emailBlurb": encoded_chunk,
            "status": "created",
            "recipients": {
                "signers": []
            },
        }
        url = f"{self._base_url}/accounts/{self._account_id}/envelopes"
        async with session.post(url, json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        envelope_id = data["envelopeId"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "envelope_id": envelope_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        url = (f"{self._base_url}/accounts/{self._account_id}"
               f"/envelopes/{loc['envelope_id']}")
        async with session.get(url) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("emailBlurb", "")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            url = (f"{self._base_url}/accounts/{self._account_id}"
                   f"/envelopes/{loc['envelope_id']}")
            payload = {"status": "voided", "voidedReason": "picard cleanup"}
            async with session.put(url, json=payload) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        url = (f"{self._base_url}/accounts/{self._account_id}"
               "/envelopes?folder_type=drafts&count=100")
        while url:
            async with session.get(url) as resp:
                resp.raise_for_status()
                body = await resp.json()
            for item in body.get("envelopes", []):
                subject = item.get("emailSubject", "")
                if not subject.startswith("picard:"):
                    continue
                token = subject[len("picard:"):]
                envelope_id = item["envelopeId"]
                chunk = self._reg.get(token, "")
                if not chunk:
                    chunk = item.get("emailBlurb", "")
                if not chunk:
                    try:
                        eu = (f"{self._base_url}/accounts/{self._account_id}"
                              f"/envelopes/{envelope_id}")
                        async with session.get(eu) as r:
                            r.raise_for_status()
                            d = await r.json()
                        chunk = d.get("emailBlurb", "")
                    except Exception:
                        continue
                if _manifest_id_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                             "envelope_id": envelope_id,
                                             "manifest": manifest_id}),
                    ))
            next_uri = body.get("nextUri")
            if next_uri:
                url = f"{self._base_url}{next_uri}"
            else:
                url = None
        return refs

    async def health_check(self) -> bool:
        if not (self._access_token and self._account_id):
            return False
        try:
            session = await self._get_session()
            url = f"{self._base_url}/accounts/{self._account_id}"
            async with session.get(url) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
