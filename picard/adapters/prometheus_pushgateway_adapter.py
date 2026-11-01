"""Prometheus Pushgateway adapter -- stores chunks as metric labels.

Encodes the chunk as a label on a gauge metric pushed to the Pushgateway.
Each chunk gets its own job/instance combination for isolation.

Requires: aiohttp
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "prometheus-pushgateway"
_API_DOCS_URL  = "https://prometheus.io/docs/prometheus/latest/querying/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _safe_label(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", s)


class PrometheusPushgatewayAdapter(Adapter):

    def __init__(
        self,
        *,
        pushgateway_url: str = "http://localhost:9091",
        job: str = "picard",
    ) -> None:
        self._base = pushgateway_url.rstrip("/")
        self._job = job
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1024,
            persistent=True,
            ordered=False,
            tags={"substrate": "prometheus-pushgateway"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        instance = f"picard-{token}"
        safe_chunk = _safe_label(encoded_chunk)[:200]
        body = (
            f'picard_chunk_info{{token="{token}",manifest_id="{manifest_id}",chunk="{safe_chunk}"}} 1\n'
            f'picard_chunk{{token="{token}"}} 1\n'
        )
        session = await self._get_session()
        url = f"{self._base}/metrics/job/{self._job}/instance/{instance}"
        async with session.put(url, data=body, headers={"Content-Type": "text/plain"}) as resp:
            resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "instance": instance, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        instance = loc["instance"]
        session = await self._get_session()
        url = f"{self._base}/metrics/job/{self._job}/instance/{instance}"
        async with session.get(url) as resp:
            if resp.status == 404:
                raise KeyError(f"chunk not found: {instance}")
            resp.raise_for_status()
            body = await resp.text()
        for line in body.splitlines():
            if line.startswith("picard_chunk_info{"):
                m = re.search(r'chunk="([^"]*)"', line)
                if m:
                    return m.group(1)
        raise KeyError(f"chunk label not found in metrics for {instance}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        instance = loc["instance"]
        session = await self._get_session()
        url = f"{self._base}/metrics/job/{self._job}/instance/{instance}"
        async with session.delete(url) as resp:
            return resp.status in (200, 202, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        url = f"{self._base}/metrics"
        async with session.get(url) as resp:
            if resp.status != 200:
                return []
            body = await resp.text()
        refs = []
        for line in body.splitlines():
            if not line.startswith("picard_chunk_info{"):
                continue
            m_mid = re.search(r'manifest_id="([^"]*)"', line)
            m_tok = re.search(r'token="([^"]*)"', line)
            if m_mid and m_tok and m_mid.group(1) == manifest_id:
                token = m_tok.group(1)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "instance": f"picard-{token}", "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/metrics") as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
