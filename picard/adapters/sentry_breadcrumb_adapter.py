"""Sentry breadcrumb adapter -- stores chunks as structured Sentry event breadcrumbs.

Sends an event to Sentry with a breadcrumb carrying the chunk in its message field.
The event also carries picard.token and picard.manifest tags for discovery.
Distinct from the generic sentry adapter which stores in event message.

Requires: sentry-sdk, Sentry DSN.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "sentry-breadcrumb"
_API_DOCS_URL  = "https://docs.sentry.io/api/"
_API_VERSION   = "v0"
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


class SentryBreadcrumbAdapter(Adapter):

    def __init__(
        self,
        *,
        dsn: str = "",
        environment: str = "picard",
    ) -> None:
        self._dsn = dsn
        self._environment = environment
        self._reg: dict[str, str] = {}
        self._event_ids: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "sentry-sdk", "substrate": "sentry-event-breadcrumb"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        import sentry_sdk

        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _send() -> str:
            with sentry_sdk.push_scope() as scope:
                scope.set_tag("picard.token", token)
                scope.set_tag("picard.manifest", manifest_id)
                scope.set_extra("picard_token", token)
                scope.set_extra("picard_manifest", manifest_id)
                scope.add_breadcrumb(
                    message=encoded_chunk,
                    category="picard",
                    level="info",
                    data={"token": token, "manifest_id": manifest_id},
                )
                event_id = sentry_sdk.capture_message(
                    f"picard:{manifest_id}:{token}",
                    level="info",
                )
            return event_id or ""

        event_id = await asyncio.to_thread(_send)
        self._reg[token] = encoded_chunk
        self._event_ids[token] = event_id
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "event_id": event_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        raise KeyError(f"sentry-breadcrumb: chunk not in session cache for token {loc['token']!r}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        self._event_ids.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({
                        "token": token,
                        "event_id": self._event_ids.get(token, ""),
                        "manifest": manifest_id,
                    }),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._dsn:
            return False
        try:
            import sentry_sdk
            sentry_sdk.init(dsn=self._dsn, environment=self._environment, traces_sample_rate=0)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        self._event_ids.clear()
