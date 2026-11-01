"""Langfuse observation adapter -- stores chunks as Langfuse span observations.

Langfuse is an open-source LLM observability platform. Data is append-only:
delete_chunk is a no-op since observability data is immutable.

Requires: aiohttp, Langfuse public_key and secret_key.
"""
from __future__ import annotations

import base64
import json
import time
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "langfuse-observation"
_DEFAULT_BASE = "https://cloud.langfuse.com"
_API_DOCS_URL  = "https://api.reference.langfuse.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:bb7553eb1c93891e"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class LangfuseObservationAdapter(Adapter):

    def __init__(
        self,
        *,
        public_key: str = "",
        secret_key: str = "",
        base_url: str = _DEFAULT_BASE,
    ) -> None:
        self._public_key = public_key
        self._secret_key = secret_key
        self._base_url = base_url.rstrip("/")
        self._reg: dict[str, str] = {}
        self._session = None

    def _auth_header(self) -> str:
        creds = base64.b64encode(f"{self._public_key}:{self._secret_key}".encode()).decode()
        return f"Basic {creds}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._auth_header(),
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=131072,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,langfuse-keys", "substrate": "langfuse-span-input",
                  "self-hostable": "true", "note": "append-only-no-delete"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        async with session.post(
            f"{self._base_url}/api/public/ingestion",
            json={"batch": [{"type": "span-create", "id": str(uuid.uuid4()), "timestamp": now,
                              "body": {
                                  "id": token,
                                  "traceId": f"picard-{manifest_id}",
                                  "name": f"picard:{manifest_id}:{token}",
                                  "startTime": now,
                                  "input": encoded_chunk,
                                  "output": "",
                              }}]},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "span_id": token, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._base_url}/api/public/observations/{loc['span_id']}",
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("input", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    f"{self._base_url}/api/public/observations",
                    params={"traceId": f"picard-{manifest_id}", "limit": "100", "page": str(page)},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                observations = data.get("data", [])
                if not observations:
                    break
                prefix = f"picard:{manifest_id}:"
                for obs in observations:
                    name = obs.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "span_id": obs["id"],
                                                      "manifest": manifest_id}),
                            ))
                total = data.get("meta", {}).get("totalItems", 0)
                if page * 100 >= total:
                    break
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "span_id": token,
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._public_key or not self._secret_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/api/public/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
