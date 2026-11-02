"""PyPI package description adapter -- stores chunks in PyPI package description fields.

Uses TestPyPI by default to avoid polluting the real index.
Requires: aiohttp, PyPI API token, package name ownership.
"""
from __future__ import annotations

import io
import json
import tarfile
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "pypi-description"
_API_DOCS_URL  = "https://warehouse.pypa.io/api-reference/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a814817879911bc6"
_AUTH_TYPE     = "none"
_TESTPYPI_UPLOAD = "https://test.pypi.org/legacy/"
_PYPI_JSON = "https://test.pypi.org/pypi/{name}/json"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _build_sdist(pkg_name: str, version: str, description: str, keywords: str) -> bytes:
    setup_py = f"""\
from setuptools import setup
setup(
    name={pkg_name!r},
    version={version!r},
    description={description!r},
    keywords={keywords!r},
    py_modules=[],
)
""".encode()
    pkg_info = f"""\
Metadata-Version: 2.1
Name: {pkg_name}
Version: {version}
Summary: {description}
Keywords: {keywords}
""".encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in [
            (f"{pkg_name}-{version}/setup.py", setup_py),
            (f"{pkg_name}-{version}/PKG-INFO", pkg_info),
        ]:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class PypiDescriptionAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        package_name_prefix: str = "picard-chunk",
        upload_url: str = _TESTPYPI_UPLOAD,
        query_url_template: str = _PYPI_JSON,
    ) -> None:
        self._token = api_token
        self._prefix = package_name_prefix
        self._upload_url = upload_url
        self._query_tmpl = query_url_template
        self._reg: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={"substrate": "pypi-package-description", "requires": "pypi-api-token"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        pkg_name = f"{self._prefix}-{token}"
        version = "0.1.0"
        sdist = _build_sdist(pkg_name, version, encoded_chunk, manifest_id)
        data = aiohttp.FormData()
        data.add_field(":action", "file_upload")
        data.add_field("name", pkg_name)
        data.add_field("version", version)
        data.add_field("summary", encoded_chunk)
        data.add_field("filetype", "sdist")
        data.add_field("pyversion", "source")
        import hashlib
        md5 = hashlib.md5(sdist, usedforsecurity=False).hexdigest()
        data.add_field("md5_digest", md5)
        data.add_field("content", io.BytesIO(sdist),
                       filename=f"{pkg_name}-{version}.tar.gz",
                       content_type="application/gzip")
        async with aiohttp.ClientSession(
            auth=aiohttp.BasicAuth("__token__", self._token)
        ) as s:
            async with s.post(self._upload_url, data=data) as resp:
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
        url = self._query_tmpl.format(name=loc["pkg_name"])
        async with aiohttp.ClientSession() as s:
            async with s.get(url) as resp:
                resp.raise_for_status()
                data = await resp.json()
        chunk = (data.get("info") or {}).get("summary", "")
        if not chunk:
            raise KeyError(f"pypi-description chunk not found: {token}")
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
            async with aiohttp.ClientSession() as s:
                async with s.get("https://test.pypi.org/pypi/pip/json") as resp:
                    return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
