"""PixelFed post adapter -- stores chunks in PixelFed post captions.

Uses the Mastodon-compatible v1 API. Uploads a 1x1 transparent PNG as the
image; the chunk lives in the status caption. Spoiler text carries the
picard token for listing.

Requires: aiohttp, PixelFed instance URL, access token.
"""

from __future__ import annotations

import base64
import io
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "pixelfed-post"
_BLANK_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class PixelfedPostAdapter(Adapter):
    """Stores chunks in PixelFed post captions via Mastodon-compatible API."""

    def __init__(self, *, instance_url: str = "", access_token: str = "") -> None:
        self._base = instance_url.rstrip("/")
        self._token = access_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=2048, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "pixelfed-instance-url,access-token",
                  "substrate": "pixelfed-post"},
        )

    async def _upload_blank_image(self) -> str:
        import aiohttp
        session = await self._get_session()
        form = aiohttp.FormData()
        form.add_field("file", io.BytesIO(_BLANK_PNG), filename="blank.png",
                       content_type="image/png")
        async with session.post(f"{self._base}/api/v1/media", data=form) as resp:
            resp.raise_for_status()
            return (await resp.json())["id"]

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        media_id = await self._upload_blank_image()
        session = await self._get_session()
        async with session.post(f"{self._base}/api/v1/statuses",
                                data={"status": encoded_chunk,
                                      "media_ids[]": media_id,
                                      "visibility": "private",
                                      "spoiler_text": f"picard:{manifest_id}:{token}"}) as resp:
            resp.raise_for_status()
            status_id = (await resp.json())["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "status_id": status_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v1/statuses/{loc['status_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        import html as _html, re
        chunk = _html.unescape(re.sub(r"<[^>]+>", "", data.get("content", ""))).strip()
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{self._base}/api/v1/statuses/{loc['status_id']}") as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            async with session.get(
                    f"{self._base}/api/v1/accounts/verify_credentials") as resp:
                if resp.status != 200:
                    return refs
                acct_id = (await resp.json())["id"]
            max_id = None
            fetched = 0
            while fetched < 200:
                params: dict = {"limit": "20"}
                if max_id:
                    params["max_id"] = max_id
                async with session.get(
                        f"{self._base}/api/v1/accounts/{acct_id}/statuses",
                        params=params) as resp:
                    if resp.status != 200:
                        break
                    statuses = await resp.json()
                if not statuses:
                    break
                for s in statuses:
                    spoiler = s.get("spoiler_text", "")
                    if spoiler.startswith(prefix):
                        tok = spoiler[len(prefix):]
                        sid = s["id"]
                        if sid not in seen:
                            seen.add(sid)
                            refs.append(StoredChunkRef(adapter_name=_NAME,
                                location=json.dumps({"token": tok, "status_id": sid,
                                                      "manifest": manifest_id})))
                max_id = statuses[-1]["id"]
                fetched += len(statuses)
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "status_id": "",
                                          "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                    f"{self._base}/api/v1/accounts/verify_credentials") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
