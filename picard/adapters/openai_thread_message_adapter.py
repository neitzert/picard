"""OpenAI thread message adapter -- stores chunks as messages in OpenAI Assistants threads.

Creates one thread per manifest and stores each chunk as a user message.
Requires: aiohttp, an OpenAI API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "openai-thread-message"
_BASE          = "https://api.openai.com/v1"
_API_DOCS_URL  = "https://platform.openai.com/docs/api-reference"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class OpenaiThreadMessageAdapter(Adapter):

    def __init__(self, *, api_key: str = "") -> None:
        self._api_key = api_key
        self._reg: dict[str, str] = {}
        self._threads: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "OpenAI-Beta": "assistants=v2",
            })
        return self._session

    async def _get_thread(self, manifest_id: str) -> str:
        if manifest_id in self._threads:
            return self._threads[manifest_id]
        session = await self._get_session()
        async with session.post(f"{_BASE}/threads", json={}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        thread_id = data["id"]
        self._threads[manifest_id] = thread_id
        return thread_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,openai-api-key", "substrate": "openai-assistants-thread"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        thread_id = await self._get_thread(manifest_id)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/threads/{thread_id}/messages",
            json={"role": "user", "content": f"picard:{manifest_id}:{token}\n{encoded_chunk}"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        msg_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "msg_id": msg_id, "thread_id": thread_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_BASE}/threads/{loc['thread_id']}/messages/{loc['msg_id']}",
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        content_blocks = data.get("content", [])
        full_text = ""
        for block in content_blocks:
            if block.get("type") == "text":
                full_text = block.get("text", {}).get("value", "")
                break
        lines = full_text.splitlines()
        chunk = "\n".join(lines[1:]) if lines and lines[0].startswith("picard:") else full_text
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{_BASE}/threads/{loc['thread_id']}/messages/{loc['msg_id']}",
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        search = f"picard:{manifest_id}:"
        thread_id = self._threads.get(manifest_id)
        if not thread_id:
            for _, chunk in self._reg.items():
                pass
            return refs
        try:
            session = await self._get_session()
            after = None
            while True:
                params: dict = {"limit": "100", "order": "asc"}
                if after:
                    params["after"] = after
                async with session.get(
                    f"{_BASE}/threads/{thread_id}/messages", params=params,
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for msg in data.get("data", []):
                    content_blocks = msg.get("content", [])
                    text = ""
                    for block in content_blocks:
                        if block.get("type") == "text":
                            text = block.get("text", {}).get("value", "")
                            break
                    if text.startswith(search):
                        header = text.splitlines()[0]
                        parts = header.split(":")
                        if len(parts) >= 4:
                            tok = parts[3]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "msg_id": msg["id"],
                                                          "thread_id": thread_id,
                                                          "manifest": manifest_id}),
                                ))
                if not data.get("has_more"):
                    break
                after = data["last_id"]
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "msg_id": "", "thread_id": thread_id,
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/models") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        self._threads.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
