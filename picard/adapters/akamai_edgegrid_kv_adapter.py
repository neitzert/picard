"""akamai-edgegrid-kv adapter -- stores chunks in Akamai EdgeKV.

Requires: aiohttp
Credentials: AKAMAI_HOST, AKAMAI_CLIENT_TOKEN, AKAMAI_CLIENT_SECRET, AKAMAI_ACCESS_TOKEN
EdgeGrid auth is implemented via HMAC-SHA256 signing.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Sequence
from urllib.parse import urlparse

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "akamai-edgegrid-kv"
_NAMESPACE = "picard"
_GROUP = "chunks"
_API_DOCS_URL  = "https://techdocs.akamai.com/edgekv/reference/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:51da87c0295760d0"
_AUTH_TYPE     = "hmac"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _edgegrid_auth_header(
    method: str,
    url: str,
    client_token: str,
    client_secret: str,
    access_token: str,
    body: bytes = b"",
) -> str:
    """Produce an EdgeGrid Authorization header."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S+0000")
    nonce = uuid.uuid4().hex

    parsed = urlparse(url)
    path_query = parsed.path + (f"?{parsed.query}" if parsed.query else "")

    if body and method.upper() in ("POST", "PUT"):
        content_hash = base64.b64encode(hashlib.sha256(body).digest()).decode()
    else:
        content_hash = ""

    ah = (
        f"EG1-HMAC-SHA256 client_token={client_token};"
        f"access_token={access_token};timestamp={timestamp};nonce={nonce};"
    )

    data_to_sign = "\t".join([
        method.upper(),
        parsed.scheme,
        parsed.netloc,
        path_query,
        "",
        content_hash,
        ah,
    ])

    signing_key = base64.b64encode(
        hmac.new(client_secret.encode(), timestamp.encode(), hashlib.sha256).digest()
    ).decode()

    signature = base64.b64encode(
        hmac.new(signing_key.encode(), data_to_sign.encode(), hashlib.sha256).digest()
    ).decode()

    return ah + f"signature={signature}"


class AkamaiEdgegridKvAdapter(Adapter):
    """Store chunks in Akamai EdgeKV using EdgeGrid authentication."""

    def __init__(
        self,
        *,
        host: str = "",
        client_token: str = "",
        client_secret: str = "",
        access_token: str = "",
        namespace_id: str = _NAMESPACE,
        group_id: str = _GROUP,
    ) -> None:
        self._host = host or os.getenv("AKAMAI_HOST", "")
        self._client_token = client_token or os.getenv("AKAMAI_CLIENT_TOKEN", "")
        self._client_secret = client_secret or os.getenv("AKAMAI_CLIENT_SECRET", "")
        self._access_token = access_token or os.getenv("AKAMAI_ACCESS_TOKEN", "")
        self._ns = namespace_id
        self._group = group_id

    def _base_url(self) -> str:
        return f"https://{self._host}/edgekv/v1/namespaces/{self._ns}/groups/{self._group}"

    def _make_headers(self, method: str, url: str, body: bytes = b"") -> dict:
        auth = _edgegrid_auth_header(
            method, url, self._client_token, self._client_secret, self._access_token, body
        )
        return {"Authorization": auth, "Content-Type": "application/json"}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=10240,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "akamai-edgekv", "type": "cdn-edge"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        item_id = f"{manifest_id}_{uuid.uuid4().hex}" if manifest_id else uuid.uuid4().hex
        url = f"{self._base_url()}/items/{item_id}"
        body = json.dumps({"data": encoded_chunk}).encode()
        headers = self._make_headers("PUT", url, body)
        async with aiohttp.ClientSession() as session:
            async with session.put(url, data=body, headers=headers) as resp:
                resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"item_id": item_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        item_id = json.loads(ref.location)["item_id"]
        url = f"{self._base_url()}/items/{item_id}"
        headers = self._make_headers("GET", url)
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        item_id = json.loads(ref.location)["item_id"]
        url = f"{self._base_url()}/items/{item_id}"
        headers = self._make_headers("DELETE", url)
        async with aiohttp.ClientSession() as session:
            async with session.delete(url, headers=headers) as resp:
                return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        url = f"{self._base_url()}/items"
        headers = self._make_headers("GET", url)
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    items = await resp.json()
                else:
                    items = []
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"item_id": item}))
            for item in items
            if isinstance(item, str) and item.startswith(manifest_id)
        ]

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"https://{self._host}/edgekv/v1/namespaces/{self._ns}"
            headers = self._make_headers("GET", url)
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers) as resp:
                    return resp.status == 200
        except Exception:
            return False
