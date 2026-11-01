"""PeerTube caption adapter -- stores chunks in video subtitle/caption files.

Each chunk becomes a caption entry on a specific video. The SRT content
encodes both the manifest_id and the chunk data.

Requires: aiohttp, PeerTube instance URL, username, password, video_uuid.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "peertube-caption"
_API_DOCS_URL  = "https://docs.joinpeertube.org/api-rest-reference.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cc3366982695de37"
_AUTH_TYPE     = "none"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _make_srt(token: str, manifest_id: str, encoded_chunk: str) -> str:
    return (
        f"1\n"
        f"00:00:00,000 --> 00:00:01,000\n"
        f"picard:{manifest_id}:{token}\n"
        f"{encoded_chunk}\n"
    )


def _parse_srt(content: str) -> tuple[str, str, str]:
    lines = content.strip().splitlines()
    if len(lines) >= 4 and lines[2].startswith("picard:"):
        parts = lines[2].split(":", 2)
        if len(parts) == 3:
            return parts[1], parts[2], lines[3]
    return "", "", ""


class PeerTubeCaptionAdapter(Adapter):
    """Stores chunks as caption files on a PeerTube video."""

    def __init__(self, *, instance_url: str = "", username: str = "",
                 password: str = "", video_uuid: str = "") -> None:
        self._base = instance_url.rstrip("/")
        self._username = username
        self._password = password
        self._video_uuid = video_uuid
        self._session = None
        self._token: str | None = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _get_token(self) -> str:
        if not self._token:
            session = await self._get_session()
            async with session.post(
                f"{self._base}/api/v1/users/token",
                data={"client_id": await self._get_client_id(),
                      "client_secret": await self._get_client_secret(),
                      "grant_type": "password",
                      "response_type": "code",
                      "username": self._username,
                      "password": self._password},
            ) as resp:
                resp.raise_for_status()
                self._token = (await resp.json())["access_token"]
        return self._token

    async def _get_client_id(self) -> str:
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v1/oauth-clients/local") as resp:
            resp.raise_for_status()
            return (await resp.json())["client_id"]

    async def _get_client_secret(self) -> str:
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v1/oauth-clients/local") as resp:
            resp.raise_for_status()
            return (await resp.json())["client_secret"]

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=2048, persistent=True, ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "peertube-url,username,password,video-uuid",
                  "substrate": "peertube-caption"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        lang = f"x-picard-{token}"
        srt_content = _make_srt(token, manifest_id, encoded_chunk)
        tok_jwt = await self._get_token()
        session = await self._get_session()
        import aiohttp
        data = aiohttp.FormData()
        data.add_field("captionfile", srt_content.encode(),
                       filename="chunk.srt", content_type="text/vtt")
        async with session.put(
            f"{self._base}/api/v1/videos/{self._video_uuid}/captions/{lang}",
            data=data,
            headers={"Authorization": f"Bearer {tok_jwt}"},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "lang": lang,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        tok_jwt = await self._get_token()
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/v1/videos/{self._video_uuid}/captions/{loc['lang']}",
            headers={"Authorization": f"Bearer {tok_jwt}"},
        ) as resp:
            resp.raise_for_status()
            content = await resp.text()
        _, _, chunk = _parse_srt(content)
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            tok_jwt = await self._get_token()
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/v1/videos/{self._video_uuid}/captions/{loc['lang']}",
                headers={"Authorization": f"Bearer {tok_jwt}"},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            tok_jwt = await self._get_token()
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/videos/{self._video_uuid}/captions",
                headers={"Authorization": f"Bearer {tok_jwt}"},
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
            for cap in data.get("data", []):
                lang = cap.get("language", {}).get("id", "")
                if not lang.startswith("x-picard-"):
                    continue
                token = lang[len("x-picard-"):]
                async with session.get(
                    f"{self._base}/api/v1/videos/{self._video_uuid}/captions/{lang}",
                    headers={"Authorization": f"Bearer {tok_jwt}"},
                ) as r2:
                    if r2.status != 200:
                        continue
                    content = await r2.text()
                mid, _, chunk = _parse_srt(content)
                if mid == manifest_id:
                    self._reg[token] = chunk
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": token, "lang": lang,
                                              "manifest": manifest_id})))
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id:
                if not any(json.loads(r.location)["token"] == tok for r in refs):
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "lang": f"x-picard-{tok}",
                                              "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._base:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/config") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
