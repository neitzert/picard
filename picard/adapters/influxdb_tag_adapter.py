"""InfluxDB tag adapter -- stores chunks as tagged measurements via InfluxDB 2.x.

Uses the line protocol write API and Flux query API. The chunk is stored as a
field value with the token and manifest_id as tags. Distinct from influxdb-field
which stores in a different measurement schema.

Requires: influxdb-client (or aiohttp), InfluxDB 2.x URL, token, org, bucket.
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "influxdb-tag"
_API_DOCS_URL  = "https://docs.influxdata.com/influxdb/v2/api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b237321858e0fb5a"
_AUTH_TYPE     = "api-key"
_MEASUREMENT = "picard_chunks_tag"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class InfluxdbTagAdapter(Adapter):

    def __init__(
        self,
        *,
        url: str = "http://localhost:8086",
        token: str = "",
        org: str = "",
        bucket: str = "picard",
    ) -> None:
        self._url = url.rstrip("/")
        self._token = token
        self._org = org
        self._bucket = bucket
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Token {self._token}",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=300,
            tags={"requires": "aiohttp,influxdb-token", "substrate": "influxdb-measurement"},
        )

    def _escape_tag(self, value: str) -> str:
        return value.replace(",", r"\,").replace(" ", r"\ ").replace("=", r"\=")

    def _escape_field(self, value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        ts_ns = time.time_ns()
        line = (
            f'{_MEASUREMENT},'
            f'token={self._escape_tag(token)},'
            f'manifest_id={self._escape_tag(manifest_id)} '
            f'chunk="{self._escape_field(encoded_chunk)}" '
            f'{ts_ns}'
        )
        session = await self._get_session()
        async with session.post(
            f"{self._url}/api/v2/write",
            params={"org": self._org, "bucket": self._bucket, "precision": "ns"},
            data=line,
            headers={"Content-Type": "text/plain; charset=utf-8"},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "ts_ns": ts_ns, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        flux = (
            f'from(bucket: "{self._bucket}")\n'
            f'  |> range(start: -30d)\n'
            f'  |> filter(fn: (r) => r._measurement == "{_MEASUREMENT}")\n'
            f'  |> filter(fn: (r) => r.token == "{loc["token"]}")\n'
            f'  |> filter(fn: (r) => r._field == "chunk")\n'
            f'  |> last()'
        )
        async with session.post(
            f"{self._url}/api/v2/query",
            params={"org": self._org},
            json={"query": flux, "type": "flux"},
        ) as resp:
            resp.raise_for_status()
            text = await resp.text()
        chunk = self._parse_flux_chunk(text)
        self._reg[loc["token"]] = chunk
        return chunk

    def _parse_flux_chunk(self, csv_text: str) -> str:
        for line in csv_text.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split(",")
            if len(parts) >= 7:
                return parts[-2].strip().strip('"')
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            predicate = f'_measurement="{_MEASUREMENT}" AND token="{loc["token"]}"'
            async with session.post(
                f"{self._url}/api/v2/delete",
                params={"org": self._org, "bucket": self._bucket},
                json={
                    "start": "1970-01-01T00:00:00Z",
                    "stop": "2999-01-01T00:00:00Z",
                    "predicate": predicate,
                },
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            flux = (
                f'from(bucket: "{self._bucket}")\n'
                f'  |> range(start: -30d)\n'
                f'  |> filter(fn: (r) => r._measurement == "{_MEASUREMENT}")\n'
                f'  |> filter(fn: (r) => r.manifest_id == "{manifest_id}")\n'
                f'  |> filter(fn: (r) => r._field == "chunk")\n'
                f'  |> last()'
            )
            async with session.post(
                f"{self._url}/api/v2/query",
                params={"org": self._org},
                json={"query": flux, "type": "flux"},
            ) as resp:
                if resp.status == 200:
                    text = await resp.text()
                    for line in text.splitlines():
                        if line.startswith("#") or not line.strip():
                            continue
                        parts = line.split(",")
                        if len(parts) >= 7:
                            tok = next(
                                (p.strip() for p in parts if "token" not in p and len(p.strip()) == 32),
                                "",
                            )
                            if not tok:
                                continue
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "ts_ns": 0, "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "ts_ns": 0, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._url or not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._url}/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
