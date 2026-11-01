"""Twitch Predictions adapter -- stores chunks in prediction outcome titles.

Each prediction has 2 outcomes; each outcome title holds up to 45 chars.
Two outcomes * 45 chars = 90 bytes per chunk (two PCHK records per predict).

Requires: aiohttp, Twitch client_id, oauth_token, broadcaster_id.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "twitch-prediction"
_BASE = "https://api.twitch.tv/helix"
_API_DOCS_URL  = "https://dev.twitch.tv/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:21dfeb967d342207"
_AUTH_TYPE     = "bearer"
_MAX_OUTCOME = 45
_MAX_CHUNK = _MAX_OUTCOME * 2 - 4


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class TwitchPredictionAdapter(Adapter):
    """Stores chunks as Twitch prediction outcome titles."""

    def __init__(self, *, client_id: str = "", oauth_token: str = "",
                 broadcaster_id: str = "") -> None:
        self._client_id = client_id
        self._oauth_token = oauth_token
        self._broadcaster_id = broadcaster_id
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Client-Id": self._client_id,
                "Authorization": f"Bearer {self._oauth_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=_MAX_CHUNK,
            persistent=True, ordered=False,
            rate_limit_per_min=5,
            tags={"requires": "twitch-client-id,oauth-token,broadcaster-id",
                  "substrate": "twitch-prediction-outcomes"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:8]
        session = await self._get_session()
        part1 = encoded_chunk[:_MAX_OUTCOME]
        part2 = encoded_chunk[_MAX_OUTCOME:_MAX_OUTCOME * 2]
        async with session.post(
            f"{_BASE}/predictions",
            json={"broadcaster_id": self._broadcaster_id,
                  "title": f"picard:{token[:12]}",
                  "outcomes": [{"title": part1}, {"title": part2 or "."}],
                  "prediction_window": 30},
        ) as resp:
            resp.raise_for_status()
            pred_id = (await resp.json())["data"][0]["id"]
        await self._lock_prediction(session, pred_id)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "pred_id": pred_id,
                                                    "manifest": manifest_id}))

    async def _lock_prediction(self, session, pred_id: str) -> None:
        try:
            async with session.patch(
                f"{_BASE}/predictions",
                json={"broadcaster_id": self._broadcaster_id,
                      "id": pred_id, "status": "LOCKED"},
            ) as resp:
                pass
        except Exception:
            pass

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_BASE}/predictions",
            params={"broadcaster_id": self._broadcaster_id, "id": loc["pred_id"]},
        ) as resp:
            resp.raise_for_status()
            data = (await resp.json())["data"]
        if not data:
            return ""
        outcomes = data[0].get("outcomes", [])
        part1 = outcomes[0]["title"] if len(outcomes) > 0 else ""
        part2 = outcomes[1]["title"] if len(outcomes) > 1 else ""
        chunk = (part1 + (part2 if part2 != "." else "")).rstrip()
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.patch(
                f"{_BASE}/predictions",
                json={"broadcaster_id": self._broadcaster_id,
                      "id": loc["pred_id"],
                      "status": "CANCELED",
                      "winning_outcome_id": ""},
            ) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(
                f"{_BASE}/predictions",
                params={"broadcaster_id": self._broadcaster_id, "first": 20},
            ) as resp:
                if resp.status != 200:
                    return refs
                preds = (await resp.json()).get("data", [])
            prefix = "picard:"
            for pred in preds:
                title = pred.get("title", "")
                if not title.startswith(prefix):
                    continue
                tok = title[len(prefix):]
                outcomes = pred.get("outcomes", [])
                part1 = outcomes[0]["title"] if len(outcomes) > 0 else ""
                part2 = outcomes[1]["title"] if len(outcomes) > 1 else ""
                chunk = part1 + (part2 if part2 != "." else "")
                if _extract_manifest(chunk) == manifest_id:
                    self._reg[tok] = chunk
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "pred_id": pred.get("id", ""),
                                              "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._client_id or not self._oauth_token:
            return False
        try:
            session = await self._get_session()
            async with session.get("https://id.twitch.tv/oauth2/validate") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
