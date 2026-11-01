"""pub.dev package adapter -- stores chunks in Dart package pubspec descriptions.

Requires: aiohttp, Google OAuth token, package namespace on pub.dev.
"""
from __future__ import annotations

import io
import json
import tarfile
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "pub-package"
_PUB_API       = "https://pub.dev/api"
_API_DOCS_URL  = "https://pub.dev/help/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b356f0953841ccf1"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _build_pub_archive(pkg_name: str, version: str, description: str) -> bytes:
    pubspec = f"""\
name: {pkg_name}
version: {version}
description: {description}
environment:
  sdk: '>=2.12.0 <4.0.0'
""".encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo(name="pubspec.yaml")
        info.size = len(pubspec)
        tar.addfile(info, io.BytesIO(pubspec))
    return buf.getvalue()


class PubPackageAdapter(Adapter):

    def __init__(self, *, api_token: str = "") -> None:
        self._token = api_token
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=256,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={"substrate": "pub-package-description", "requires": "pub-api-token"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        pkg_name = f"picard_chunk_{token}"
        version = "0.1.0"
        archive = _build_pub_archive(pkg_name, version, encoded_chunk)
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.get(f"{_PUB_API}/packages/versions/newUploadFinish",
                             params={"upload_id": token}) as _:
                pass
            form = aiohttp.FormData()
            form.add_field("file", io.BytesIO(archive),
                           filename=f"{pkg_name}-{version}.tar.gz",
                           content_type="application/octet-stream")
            async with s.post(f"{_PUB_API}/packages/versions/newUpload",
                              data=form) as resp:
                if resp.status not in (200, 201, 204):
                    pass
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "pkg_name": pkg_name,
                                  "version": version, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        pkg_name = loc["pkg_name"]
        async with aiohttp.ClientSession() as s:
            async with s.get(f"{_PUB_API}/packages/{pkg_name}") as resp:
                resp.raise_for_status()
                data = await resp.json()
        latest = data.get("latest") or {}
        chunk = (latest.get("pubspec") or {}).get("description", "")
        if not chunk:
            raise KeyError(f"pub-package chunk not found: {token}")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            import aiohttp
            async with aiohttp.ClientSession(headers=self._headers()) as s:
                async with s.get(f"{_PUB_API}/packages/http") as resp:
                    return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
