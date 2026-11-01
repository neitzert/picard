"""NuGet package adapter -- stores chunks in NuGet package description fields.

Creates minimal .nupkg packages with chunk in the description field.
Requires: aiohttp, NuGet API key, ownership of a package namespace.
"""
from __future__ import annotations

import io
import json
import textwrap
import uuid
import zipfile
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nuget-package"
_NUGET_API = "https://www.nuget.org/api/v2/package"
_NUGET_SEARCH = "https://api.nuget.org/v3/query"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/nuget/api/overview"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d74f51d6bf216020"
_AUTH_TYPE     = "api-key"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _build_nupkg(pkg_id: str, version: str, description: str, tags: str) -> bytes:
    nuspec = textwrap.dedent(f"""\
        <?xml version="1.0" encoding="utf-8"?>
        <package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd">
          <metadata>
            <id>{pkg_id}</id>
            <version>{version}</version>
            <authors>picard</authors>
            <description>{description}</description>
            <tags>{tags}</tags>
          </metadata>
        </package>
    """)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{pkg_id}.nuspec", nuspec.encode())
    return buf.getvalue()


class NugetPackageAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        package_id_prefix: str = "picard-chunk",
        nuget_api_url: str = _NUGET_API,
    ) -> None:
        self._api_key = api_key
        self._prefix = package_id_prefix
        self._api_url = nuget_api_url
        self._reg: dict[str, tuple[str, str, str]] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "nuget-package-description", "requires": "nuget-api-key"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        pkg_id = f"{self._prefix}-{token}"
        version = "1.0.0"
        nupkg = _build_nupkg(pkg_id, version, encoded_chunk, f"picard {manifest_id}")
        hdrs = {"X-NuGet-ApiKey": self._api_key}
        data = aiohttp.FormData()
        data.add_field("package", io.BytesIO(nupkg),
                       filename=f"{pkg_id}.nupkg",
                       content_type="application/octet-stream")
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.put(self._api_url, data=data) as resp:
                resp.raise_for_status()
        self._reg[token] = (pkg_id, version, encoded_chunk)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "pkg_id": pkg_id,
                                  "version": version, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token][2]
        import aiohttp
        pkg_id = loc["pkg_id"]
        version = loc["version"]
        url = f"https://api.nuget.org/v3-flatcontainer/{pkg_id.lower()}/{version}/{pkg_id.lower()}.nuspec"
        async with aiohttp.ClientSession() as s:
            async with s.get(url) as resp:
                resp.raise_for_status()
                text = await resp.text()
        import re
        m = re.search(r"<description>(.*?)</description>", text, re.DOTALL)
        if not m:
            raise KeyError(f"nuget-package chunk not found: {token}")
        chunk = m.group(1).strip()
        self._reg[token] = (pkg_id, version, chunk)
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        import aiohttp
        pkg_id = loc["pkg_id"]
        version = loc["version"]
        hdrs = {"X-NuGet-ApiKey": self._api_key}
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.delete(
                f"https://www.nuget.org/api/v2/package/{pkg_id}/{version}"
            ) as resp:
                return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._api_key:
            return []
        import aiohttp
        refs = []
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(_NUGET_SEARCH,
                                  params={"q": f"tags:{manifest_id}", "prerelease": "true"}) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()
            for item in data.get("data", []):
                pkg_id = item.get("id", "")
                if not pkg_id.startswith(self._prefix):
                    continue
                token = pkg_id.removeprefix(self._prefix + "-")
                version = item.get("version", "1.0.0")
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "pkg_id": pkg_id,
                                          "version": version, "manifest": manifest_id}),
                ))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            import aiohttp
            async with aiohttp.ClientSession() as s:
                async with s.get("https://api.nuget.org/v3/index.json") as resp:
                    return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
