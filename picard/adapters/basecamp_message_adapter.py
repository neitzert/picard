"""Basecamp message adapter -- stores chunks as Basecamp message board posts.

Requires: aiohttp, a Basecamp OAuth bearer token, account_id, project_id, board_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "basecamp-message"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BasecampMessageAdapter(Adapter):

    def __init__(
        self,
        *,
        oauth_token: str = "",
        account_id: str = "",
        project_id: str = "",
        board_id: str = "",
    ) -> None:
        self._token = oauth_token
        self._account_id = account_id
        self._project_id = project_id
        self._board_id = board_id
        self._reg: dict[str, str] = {}
        self._session = None

    def _base(self) -> str:
        return f"https://3.basecampapi.com/{self._account_id}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
                "User-Agent": "PICARD/0.5 (picard-store)",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,basecamp-oauth-token", "substrate": "basecamp-message"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        url = f"{self._base()}/buckets/{self._project_id}/message_boards/{self._board_id}/messages.json"
        async with session.post(url, json={
            "subject": f"picard:{manifest_id}:{token}",
            "content": encoded_chunk,
            "status": "active",
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        msg_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "msg_id": msg_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        url = f"{self._base()}/buckets/{self._project_id}/messages/{loc['msg_id']}.json"
        async with session.get(url) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["content"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        url = f"{self._base()}/buckets/{self._project_id}/recordings/{loc['msg_id']}/status/trashed.json"
        async with session.patch(url) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            url: str | None = (
                f"{self._base()}/buckets/{self._project_id}/message_boards/{self._board_id}/messages.json"
            )
            while url:
                async with session.get(url) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                    link_header = resp.headers.get("Link", "")
                for msg in data if isinstance(data, list) else []:
                    subj = msg.get("subject", "")
                    if subj.startswith(prefix):
                        tok = subj[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "msg_id": msg["id"],
                                                      "manifest": manifest_id}),
                            ))
                next_url = None
                if 'rel="next"' in link_header:
                    for part in link_header.split(","):
                        if 'rel="next"' in part:
                            next_url = part.split(";")[0].strip().strip("<>")
                url = next_url
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "msg_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._account_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base()}/projects.json") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
