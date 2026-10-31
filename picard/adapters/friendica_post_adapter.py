"""Friendica post adapter -- stores chunks as Friendica posts.

Uses the Mastodon-compatible API (v1/statuses).
Requires: aiohttp, Friendica instance URL, username, password.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "friendica-post"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class FriendicaPostAdapter(Adapter):
    """Stores chunks as Friendica posts via Mastodon-compatible API."""

    def __init__(self, *, instance_url: str = "", username: str = "",
                 password: str = "") -> None:
        self._base = instance_url.rstrip("/")
        self._username = username
        self._password = password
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
                f"{self._base}/oauth/token",
                data={"grant_type": "password",
                      "username": self._username,
                      "password": self._password,
                      "scope": "read write"},
            ) as resp:
                resp.raise_for_status()
                self._token = (await resp.json()).get("access_token", "")
        return self._token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=4096, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "friendica-url,username,password",
                  "substrate": "friendica-post"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        tok = await self._get_token()
        session = await self._get_session()
        status_text = f"#picard_{manifest_id}_{token}\n{encoded_chunk}"
        async with session.post(
            f"{self._base}/api/v1/statuses",
            json={"status": status_text, "visibility": "private"},
            headers={"Authorization": f"Bearer {tok}"},
        ) as resp:
            resp.raise_for_status()
            status_id = (await resp.json()).get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "status_id": status_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        tok = await self._get_token()
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/v1/statuses/{loc['status_id']}",
            headers={"Authorization": f"Bearer {tok}"},
        ) as resp:
            resp.raise_for_status()
            content = (await resp.json()).get("content", "")
        lines = content.splitlines()
        chunk = lines[-1] if len(lines) >= 2 else content
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            tok = await self._get_token()
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/v1/statuses/{loc['status_id']}",
                headers={"Authorization": f"Bearer {tok}"},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            tok = await self._get_token()
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/accounts/verify_credentials",
                headers={"Authorization": f"Bearer {tok}"},
            ) as resp:
                resp.raise_for_status()
                acct_id = (await resp.json()).get("id", "")
            max_id = None
            while True:
                params: dict = {"limit": "40"}
                if max_id:
                    params["max_id"] = max_id
                async with session.get(
                    f"{self._base}/api/v1/accounts/{acct_id}/statuses",
                    params=params,
                    headers={"Authorization": f"Bearer {tok}"},
                ) as resp:
                    if resp.status != 200:
                        break
                    statuses = await resp.json()
                if not statuses:
                    break
                max_id = statuses[-1]["id"]
                for st in statuses:
                    content = st.get("content", "")
                    tag = f"#picard_{manifest_id}_"
                    if tag in content:
                        lines = content.splitlines()
                        chunk = lines[-1] if len(lines) >= 2 else content
                        tok_match = ""
                        for line in lines:
                            if tag in line:
                                tok_match = line.split(tag)[-1].split()[0]
                                break
                        self._reg[tok_match] = chunk
                        refs.append(StoredChunkRef(adapter_name=_NAME,
                            location=json.dumps({"token": tok_match,
                                                  "status_id": st["id"],
                                                  "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._username:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/instance") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
