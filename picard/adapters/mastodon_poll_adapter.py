"""Mastodon poll adapter -- stores chunks as poll option text in Mastodon polls.

Each chunk is split across poll options (max 50 chars each, up to 4 options).
The poll question carries "picard:<manifest_id>:<token>" as its status text.
Polls expire after 7 days; results are reconstructed by reading option text.

Requires: aiohttp, Mastodon instance URL, access token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mastodon-poll"
_API_DOCS_URL  = "https://docs.joinmastodon.org/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e4e88b6cb9cdd62f"
_AUTH_TYPE     = "bearer"
_OPT_MAX = 50
_MAX_OPTS = 4


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _chunk_to_options(text: str) -> list[str]:
    opts = []
    for i in range(0, len(text), _OPT_MAX):
        opts.append(text[i:i + _OPT_MAX])
        if len(opts) == _MAX_OPTS:
            break
    while len(opts) < 2:
        opts.append(" ")
    return opts


def _options_to_chunk(options: list[str]) -> str:
    return "".join(o.rstrip(" ") if o.strip() else "" for o in options)


class MastodonPollAdapter(Adapter):
    """Stores chunks in Mastodon poll options."""

    def __init__(self, *, instance_url: str = "", access_token: str = "") -> None:
        self._base = instance_url.rstrip("/")
        self._token = access_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}"}
            )
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=_OPT_MAX * _MAX_OPTS,
            persistent=True,
            ordered=False,
            ttl_seconds=604800,
            rate_limit_per_min=10,
            tags={"requires": "mastodon-instance-url,access-token",
                  "substrate": "mastodon-poll"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        options = _chunk_to_options(encoded_chunk)
        session = await self._get_session()
        form: dict = {
            "status": f"picard:{manifest_id}:{token}",
            "visibility": "direct",
            "poll[expires_in]": "604800",
            "poll[multiple]": "false",
        }
        for i, opt in enumerate(options):
            form[f"poll[options][]"] = opt
        # aiohttp multidict -- send one at a time with the same key
        import aiohttp
        data = aiohttp.FormData()
        data.add_field("status", f"picard:{manifest_id}:{token}")
        data.add_field("visibility", "direct")
        data.add_field("poll[expires_in]", "604800")
        data.add_field("poll[multiple]", "false")
        for opt in options:
            data.add_field("poll[options][]", opt)
        async with session.post(
            f"{self._base}/api/v1/statuses", data=data
        ) as resp:
            resp.raise_for_status()
            result = await resp.json()
        status_id = result["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "status_id": status_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/v1/statuses/{loc['status_id']}"
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        poll = data.get("poll") or {}
        options = [o["title"] for o in poll.get("options", [])]
        chunk = _options_to_chunk(options)
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/v1/statuses/{loc['status_id']}"
            ) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/accounts/verify_credentials"
            ) as resp:
                if resp.status != 200:
                    return refs
                acct_id = (await resp.json())["id"]
            max_id = None
            fetched = 0
            while fetched < 500:
                params: dict = {"limit": "40"}
                if max_id:
                    params["max_id"] = max_id
                async with session.get(
                    f"{self._base}/api/v1/accounts/{acct_id}/statuses",
                    params=params,
                ) as resp:
                    if resp.status != 200:
                        break
                    statuses = await resp.json()
                if not statuses:
                    break
                for s in statuses:
                    import html as _html, re
                    content = _html.unescape(
                        re.sub(r"<[^>]+>", "", s.get("content", ""))
                    ).strip()
                    if content.startswith(prefix):
                        tok = content[len(prefix):]
                        sid = s["id"]
                        if sid not in seen:
                            seen.add(sid)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok,
                                                      "status_id": sid,
                                                      "manifest": manifest_id}),
                            ))
                max_id = statuses[-1]["id"]
                fetched += len(statuses)
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": tok, "status_id": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/accounts/verify_credentials"
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
