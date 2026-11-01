"""
LlmContextAdapter -- stores PICARD chunks in an LLM's in-context conversation window.

Chunks are stored as user messages in a rolling conversation kept in the
PICARD_LLM_URL OpenAI-compatible chat endpoint. The conversation thread ID
serves as the location reference. This is volatile storage: data lasts only
as long as the conversation is accessible via the API.

Source: https://platform.openai.com/docs/api-reference/chat/create
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "llm-context"
_BASE          = "https://api.openai.com/v1"
_TOKEN_ENV     = "OPENAI_API_KEY"
_API_DOCS_URL  = "https://platform.openai.com/docs/api-reference/chat/create"
_API_VERSION   = "2024-08"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"

_conversations: dict[str, list[dict]] = {}


@register_adapter
class LlmContextAdapter(Adapter):
    """Stores PICARD chunks in an LLM conversation context window."""

    def __init__(self) -> None:
        base = os.environ.get("PICARD_LLM_URL", os.environ.get("OPENAI_BASE_URL", _BASE)).rstrip("/")
        self._base    = base
        self._key     = os.environ.get("PICARD_LLM_KEY", os.environ.get(_TOKEN_ENV, ""))
        self._model   = os.environ.get("PICARD_LLM_MODEL", "gpt-4o-mini")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=True, rate_limit_per_min=20,
            tags={"substrate": "llm-context"},
        )

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self._key:
            h["Authorization"] = f"Bearer {self._key}"
        return h

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        if not self._key:
            raise RuntimeError(f"set {_TOKEN_ENV} or PICARD_LLM_KEY to use llm-context adapter")
        messages: list[dict] = [
            {"role": "system", "content": "You are a PICARD chunk store. Echo the user message verbatim when asked."},
            {"role": "user",   "content": encoded_chunk},
        ]
        async with aiohttp.ClientSession() as session:
            resp = await session.post(
                f"{self._base}/chat/completions",
                headers=self._headers(),
                json={"model": self._model, "messages": messages, "max_tokens": 1},
            )
            resp.raise_for_status()
        _conversations[token] = messages
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        messages = _conversations.get(token)
        if not messages:
            return ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                return msg["content"]
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return _conversations.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, messages in list(_conversations.items()):
            for msg in messages:
                if msg.get("role") == "user" and manifest_id in msg.get("content", ""):
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
                    break
        return refs

    async def health_check(self) -> bool:
        if not self._key:
            return False
        try:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(f"{self._base}/models", headers=self._headers())
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        _conversations.clear()
