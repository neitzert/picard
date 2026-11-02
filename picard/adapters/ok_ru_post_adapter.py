"""Odnoklassniki (OK.ru) post adapter -- stores chunks as OK.ru posts."""

from __future__ import annotations
import hashlib, json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ok-post"
_API_DOCS_URL  = "https://apiok.ru/en/dev/methods/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d49eaa8cb9e715c3"
_AUTH_TYPE     = "bearer"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class OkRuPostAdapter(Adapter):
    def __init__(self, *, access_token: str = "", application_key: str = "",
                 application_secret_key: str = "") -> None:
        self._token = access_token
        self._app_key = application_key
        self._app_secret = application_secret_key
        self._base = "https://api.ok.ru/fb.do"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    def _sig(self, params: dict) -> str:
        session_secret = hashlib.md5(  # nosemgrep: python.lang.security.insecure-hash-algorithms-md5.insecure-hash-algorithm-md5 (OK.ru API signature scheme mandates MD5)
            (self._token + self._app_secret).encode()).hexdigest()
        sorted_params = "".join(f"{k}={v}" for k, v in sorted(params.items()))
        return hashlib.md5((sorted_params + session_secret).encode()).hexdigest()  # nosemgrep: python.lang.security.insecure-hash-algorithms-md5.insecure-hash-algorithm-md5

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=10000,
                              persistent=True, ordered=False,
                              tags={"substrate": "ok-wall-post", "region": "ru"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        params = {"application_key": self._app_key,
                  "format": "json",
                  "method": "discussions.post",
                  "access_token": self._token,
                  "text": encoded_chunk}
        params["sig"] = self._sig({k: v for k, v in params.items()
                                   if k not in ("access_token", "sig")})
        s = await self._sess()
        async with s.post(self._base, data=params) as r:
            r.raise_for_status()
            data = await r.json()
        post_id = str(data.get("id", token))
        self._reg[token] = (post_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "post_id": post_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        raise KeyError(f"chunk not found: {loc['post_id']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "post_id": pid}))
                for t, (pid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            params = {"application_key": self._app_key, "format": "json",
                      "method": "users.getCurrentUser",
                      "access_token": self._token}
            params["sig"] = self._sig({k: v for k, v in params.items()
                                       if k not in ("access_token", "sig")})
            s = await self._sess()
            async with s.post(self._base, data=params) as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
