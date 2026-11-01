"""npm package adapter -- stores chunks in npm package description fields.

Publishes minimal packages to the npm registry.
Requires: aiohttp, npm authentication token, package scope ownership.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "npm-package"
_NPM_BASE      = "https://registry.npmjs.org"
_API_DOCS_URL  = "https://docs.npmjs.com/cli/"
_API_VERSION   = "v10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NpmPackageAdapter(Adapter):

    def __init__(
        self,
        *,
        npm_token: str = "",
        package_scope: str = "@picard-chunks",
        registry_url: str = _NPM_BASE,
    ) -> None:
        self._token = npm_token
        self._scope = package_scope
        self._registry = registry_url.rstrip("/")
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "npm-package-description", "requires": "npm-token"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        import base64
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        pkg_name = f"{self._scope}/picard-{token}"
        version = "1.0.0"
        pkg_json = json.dumps({
            "name": pkg_name,
            "version": version,
            "description": encoded_chunk,
            "keywords": ["picard", manifest_id],
            "license": "MIT",
        }).encode()
        readme = f"picard chunk storage\nmanifest: {manifest_id}\n".encode()
        # Minimal tarball: package/package.json + package/README.md
        import io, tarfile, gzip
        tar_buf = io.BytesIO()
        with tarfile.open(fileobj=tar_buf, mode="w:gz") as tar:
            for name, data in [("package/package.json", pkg_json), ("package/README.md", readme)]:
                info = tarfile.TarInfo(name=name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        tgz_b64 = base64.b64encode(tar_buf.getvalue()).decode()
        publish_body = {
            "_id": pkg_name,
            "name": pkg_name,
            "description": encoded_chunk,
            "dist-tags": {"latest": version},
            "versions": {
                version: {
                    "name": pkg_name,
                    "version": version,
                    "description": encoded_chunk,
                    "keywords": ["picard", manifest_id],
                    "dist": {"tarball": f"{self._registry}/{pkg_name}/-/{token}-{version}.tgz"},
                }
            },
            "_attachments": {
                f"{pkg_name.replace('/', '%2f')}-{version}.tgz": {
                    "content_type": "application/octet-stream",
                    "data": tgz_b64,
                    "length": len(tar_buf.getvalue()),
                }
            },
        }
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.put(
                f"{self._registry}/{pkg_name.replace('/', '%2f')}",
                json=publish_body,
            ) as resp:
                resp.raise_for_status()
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
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.get(
                f"{self._registry}/{pkg_name.replace('/', '%2f')}"
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        chunk = data.get("description", "")
        if not chunk:
            raise KeyError(f"npm-package chunk not found: {token}")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        import aiohttp
        pkg_name = loc["pkg_name"]
        version = loc["version"]
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.delete(
                f"{self._registry}/{pkg_name.replace('/', '%2f')}/-rev/1-{loc['token']}"
            ) as resp:
                return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            import aiohttp
            async with aiohttp.ClientSession(headers=self._headers()) as s:
                async with s.get(f"{self._registry}/-/whoami") as resp:
                    return resp.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
