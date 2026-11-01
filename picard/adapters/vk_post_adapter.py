"""VKontakte (VK) wall post adapter -- stores chunks as VK wall posts."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "vk-post"
_API_DOCS_URL  = "https://dev.vk.com/reference"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class VkPostAdapter(Adapter):
    def __init__(self, *, access_token: str = "", owner_id: str = "",
                 api_version: str = "5.131") -> None:
        self._token = access_token
        self._owner = owner_id
        self._v = api_version
        self._base = "https://api.vk.com/method"
        self._reg: dict[str, tuple[str, str]] = {}  # token -> (post_id, chunk)
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _call(self, method: str, **params):
        s = await self._sess()
        params.update(access_token=self._token, v=self._v)
        async with s.get(f"{self._base}/{method}", params=params) as r:
            r.raise_for_status()
            data = await r.json()
            if "error" in data:
                raise RuntimeError(data["error"].get("error_msg", "VK API error"))
            return data.get("response")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=4096,
                              persistent=True, ordered=False,
                              tags={"substrate": "vk-wall-post", "region": "ru"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest = _manifest_from(encoded_chunk)
        message = f"#picard_{manifest}\n{encoded_chunk}"
        resp = await self._call("wall.post", message=message,
                                owner_id=self._owner or None,
                                from_group=0)
        post_id = str(resp["post_id"])
        self._reg[token] = (post_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "post_id": post_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        posts = await self._call("wall.getById",
                                 posts=f"{self._owner}_{loc['post_id']}")
        if posts:
            text = posts[0].get("text", "")
            lines = text.splitlines()
            for line in lines:
                if line.startswith("PCHK:"):
                    return line
        raise KeyError(f"chunk not found: {loc['post_id']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        await self._call("wall.delete", post_id=loc["post_id"],
                         owner_id=self._owner or None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        results = []
        for token, (post_id, chunk) in self._reg.items():
            if _manifest_from(chunk) == manifest_id:
                results.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": token, "post_id": post_id})))
        return results

    async def health_check(self) -> bool:
        try:
            await self._call("account.getProfileInfo")
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
