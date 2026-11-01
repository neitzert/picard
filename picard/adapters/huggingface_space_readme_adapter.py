"""HuggingFace Space README adapter -- stores chunks in a HF Space README.md.

Embeds chunks as HTML comments in the README. Rate-limited to 10/min because
updates trigger Space rebuilds. Best used as single-chunk storage per Space.

Requires: aiohttp, a HuggingFace API token, repo_id (e.g. "username/picard-space").
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "huggingface-space-readme"
_HUB = "https://huggingface.co"
_API = "https://huggingface.co/api"
_API_DOCS_URL  = "https://huggingface.co/docs/hub/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4b99635a0fcce213"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _parse_comments(content: str) -> list[dict]:
    results = []
    pattern = r"<!-- picard:([^:]+):([^\s]+)\n(.*?)\n-->"
    for m in re.finditer(pattern, content, re.DOTALL):
        results.append({"manifest_id": m.group(1), "token": m.group(2), "data": m.group(3)})
    return results


class HuggingfaceSpaceReadmeAdapter(Adapter):

    def __init__(self, *, api_token: str = "", repo_id: str = "") -> None:
        self._api_token = api_token
        self._repo_id = repo_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_token}",
                "Content-Type": "application/json",
            })
        return self._session

    async def _read_readme(self) -> str:
        session = await self._get_session()
        async with session.get(
            f"{_HUB}/spaces/{self._repo_id}/resolve/main/README.md",
        ) as resp:
            if resp.status == 404:
                return ""
            resp.raise_for_status()
            return await resp.text()

    async def _write_readme(self, content: str, summary: str) -> None:
        session = await self._get_session()
        async with session.post(
            f"{_API}/spaces/{self._repo_id}/commit/main",
            json={"operations": [{"action": "upsert", "path": "README.md",
                                   "content": content}],
                  "summary": summary},
        ) as resp:
            resp.raise_for_status()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=524288,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "aiohttp,huggingface-api-token", "substrate": "hf-space-readme",
                  "note": "triggers-space-rebuild-on-write"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        readme = await self._read_readme()
        new_comment = f"<!-- picard:{manifest_id}:{token}\n{encoded_chunk}\n-->"
        readme = readme.rstrip() + "\n" + new_comment + "\n"
        await self._write_readme(readme, f"picard write {token}")
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        readme = await self._read_readme()
        for block in _parse_comments(readme):
            if block["token"] == loc["token"]:
                chunk = block["data"]
                self._reg[loc["token"]] = chunk
                return chunk
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        readme = await self._read_readme()
        token = loc["token"]
        pattern = rf"<!-- picard:[^:]+:{re.escape(token)}\n.*?\n-->\n?"
        new_readme = re.sub(pattern, "", readme, flags=re.DOTALL)
        if new_readme != readme:
            await self._write_readme(new_readme, f"picard delete {token}")
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            readme = await self._read_readme()
            for block in _parse_comments(readme):
                if block["manifest_id"] == manifest_id:
                    tok = block["token"]
                    if tok not in seen:
                        seen.add(tok)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"token": tok, "manifest": manifest_id}),
                        ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/whoami-v2") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
