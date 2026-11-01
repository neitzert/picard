"""HelloSign (Dropbox Sign) adapter -- stores chunks in signature request message."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hellosign-signature-request"
_API_BASE = "https://api.hellosign.com/v3"
_API_DOCS_URL  = "https://developers.hellosign.com/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f6f9728c3463cc60"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HellosignSignatureRequestAdapter(Adapter):
    """Stores chunks in HelloSign signature request message field."""

    def __init__(self, *, api_key: str = "", base_url: str = _API_BASE) -> None:
        self._api_key = api_key or os.getenv("HELLOSIGN_API_KEY", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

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
            rate_limit_per_min=10,
            tags={"requires": "aiohttp", "substrate": "hellosign"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        data = {
            "title": f"picard:{token}",
            "subject": f"picard:{token}",
            "message": encoded_chunk,
            "signers[0][email_address]": "noreply@example.com",
            "signers[0][name]": "picard",
            "test_mode": "1",
        }
        async with session.post(
                f"{self._base_url}/signature_request/send",
                data=data) as resp:
            resp.raise_for_status()
            body = await resp.json()
        request_id = body["signature_request"]["signature_request_id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "request_id": request_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        async with session.get(
                f"{self._base_url}/signature_request/{loc['request_id']}") as resp:
            resp.raise_for_status()
            body = await resp.json()
        chunk = body["signature_request"].get("message", "")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.post(
                    f"{self._base_url}/signature_request/cancel/{loc['request_id']}") as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with session.get(
                    f"{self._base_url}/signature_request/list",
                    params={"page": page, "page_size": 100}) as resp:
                resp.raise_for_status()
                body = await resp.json()
            items = body.get("signature_requests", [])
            if not items:
                break
            for item in items:
                title = item.get("title", "")
                if not title.startswith("picard:"):
                    continue
                token = title[len("picard:"):]
                request_id = item["signature_request_id"]
                chunk = self._reg.get(token, "")
                if not chunk:
                    chunk = item.get("message", "")
                if _manifest_id_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                             "request_id": request_id,
                                             "manifest": manifest_id}),
                    ))
            list_info = body.get("list_info", {})
            if page >= list_info.get("num_pages", 1):
                break
            page += 1
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/account") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
