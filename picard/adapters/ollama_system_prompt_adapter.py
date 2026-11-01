"""Ollama system prompt adapter -- stores chunks as Ollama model system prompts.

Each chunk creates a new model variant named picard-{token} with the chunk
embedded in the Modelfile SYSTEM block. persistent=False because this relies
on local Ollama model storage which doesn't survive reinstalls.

Requires: aiohttp, Ollama running locally, base model already pulled.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ollama-system-prompt"
_DEFAULT_BASE = "http://localhost:11434"
_API_DOCS_URL  = "https://github.com/ollama/ollama/blob/main/docs/api.md"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f3c4cf51e4ddd2e0"
_AUTH_TYPE     = "none"
_DEFAULT_MODEL = "llama3.2:3b"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class OllamaSystemPromptAdapter(Adapter):

    def __init__(
        self,
        *,
        base_url: str = _DEFAULT_BASE,
        base_model: str = _DEFAULT_MODEL,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._base_model = base_model
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={"Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=131072,
            persistent=False,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp,ollama-local", "substrate": "ollama-model-system-prompt",
                  "note": "local-ollama-model-per-chunk"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        model_name = f"picard-{token}"
        modelfile = f'FROM {self._base_model}\nSYSTEM """{encoded_chunk}"""'
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/create",
            json={"name": model_name, "modelfile": modelfile, "stream": False},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "model_name": model_name,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/show",
            json={"name": loc["model_name"]},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        modelfile = data.get("modelfile", "")
        chunk = _extract_system(modelfile)
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{self._base_url}/api/delete",
            json={"name": loc["model_name"]},
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/api/tags") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for model in data.get("models", []):
                        name = model.get("name", "")
                        if not name.startswith("picard-"):
                            continue
                        tok = name[len("picard-"):]
                        if tok in self._reg:
                            if _manifest_id_from_chunk(self._reg[tok]) == manifest_id:
                                if tok not in seen:
                                    seen.add(tok)
                                    refs.append(StoredChunkRef(
                                        adapter_name=_NAME,
                                        location=json.dumps({"token": tok, "model_name": name,
                                                              "manifest": manifest_id}),
                                    ))
                        else:
                            try:
                                chunk = await self.read_chunk(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "model_name": name,
                                                          "manifest": ""}),
                                ))
                                if _manifest_id_from_chunk(chunk) == manifest_id and tok not in seen:
                                    seen.add(tok)
                                    refs.append(StoredChunkRef(
                                        adapter_name=_NAME,
                                        location=json.dumps({"token": tok, "model_name": name,
                                                              "manifest": manifest_id}),
                                    ))
                            except Exception:
                                pass
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "model_name": f"picard-{token}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/api/tags") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None


def _extract_system(modelfile: str) -> str:
    for line in modelfile.splitlines():
        if line.upper().startswith("SYSTEM "):
            raw = line[7:].strip()
            if raw.startswith('"""') and raw.endswith('"""'):
                return raw[3:-3]
            if raw.startswith('"') and raw.endswith('"'):
                return raw[1:-1]
            return raw
    return ""
