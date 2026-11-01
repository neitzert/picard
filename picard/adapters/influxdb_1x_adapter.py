"""InfluxDB 1.x adapter -- stores chunks via line protocol write and SQL-like query.

Uses the InfluxDB 1.x HTTP API (/write and /query endpoints). Distinct from
influxdb-tag (which targets InfluxDB 2.x Flux API). The chunk is stored as a
field in the picard_chunks_1x measurement.
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Sequence
from urllib.parse import quote

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "influxdb-1x"
_API_DOCS_URL  = "https://docs.influxdata.com/influxdb/v2/api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b237321858e0fb5a"
_AUTH_TYPE     = "api-key"
_MEASUREMENT = "picard_chunks_1x"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _escape_tag(v: str) -> str:
    return v.replace(",", r"\,").replace("=", r"\=").replace(" ", r"\ ")


def _escape_field(v: str) -> str:
    return v.replace('"', '\\"')


class Influxdb1xAdapter(Adapter):

    def __init__(
        self,
        *,
        url: str = "http://localhost:8086",
        database: str = "picard",
        user: str = "",
        password: str = "",
    ) -> None:
        self._url = url.rstrip("/")
        self._db = database
        self._user = user
        self._password = password

    def _auth(self):
        if self._user:
            return (self._user, self._password)
        return None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "influxdb-1x-measurement", "timeseries": "influxdb"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        ts_ns = time.time_ns()
        # Line protocol: measurement,tag_key=tag_val field_key="field_val" timestamp_ns
        line = (
            f"{_MEASUREMENT},"
            f"token={_escape_tag(token)},"
            f"manifest_id={_escape_tag(manifest_id)} "
            f'chunk="{_escape_field(encoded_chunk)}" '
            f"{ts_ns}"
        )
        url = f"{self._url}/write?db={quote(self._db)}&precision=ns"
        async with aiohttp.ClientSession() as s:
            async with s.post(url, data=line.encode(), auth=aiohttp.BasicAuth(self._user or "anonymous", self._password) if self._user else None) as r:
                if r.status not in (204, 200):
                    r.raise_for_status()
        loc = json.dumps({"token": token, "ts_ns": ts_ns})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        token = loc["token"]
        q = f"SELECT chunk FROM {_MEASUREMENT} WHERE token='{token}' ORDER BY time DESC LIMIT 1"
        url = f"{self._url}/query?db={quote(self._db)}&q={quote(q)}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, auth=aiohttp.BasicAuth(self._user, self._password) if self._user else None) as r:
                r.raise_for_status()
                data = await r.json()
        series = data["results"][0].get("series", [])
        if not series:
            raise KeyError(f"chunk {token} not found")
        cols = series[0]["columns"]
        vals = series[0]["values"][0]
        row = dict(zip(cols, vals))
        return row["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        token = loc["token"]
        q = f"DELETE FROM {_MEASUREMENT} WHERE token='{token}'"
        url = f"{self._url}/query?db={quote(self._db)}&q={quote(q)}"
        async with aiohttp.ClientSession() as s:
            async with s.post(url, auth=aiohttp.BasicAuth(self._user, self._password) if self._user else None) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        q = f"SELECT token, chunk FROM {_MEASUREMENT} WHERE manifest_id='{manifest_id}'"
        url = f"{self._url}/query?db={quote(self._db)}&q={quote(q)}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, auth=aiohttp.BasicAuth(self._user, self._password) if self._user else None) as r:
                r.raise_for_status()
                data = await r.json()
        series = data["results"][0].get("series", [])
        if not series:
            return []
        cols = series[0]["columns"]
        refs = []
        for vals in series[0]["values"]:
            row = dict(zip(cols, vals))
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": row["token"]}),
            ))
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp
            url = f"{self._url}/ping"
            async with aiohttp.ClientSession() as s:
                async with s.get(url) as r:
                    return r.status == 204
        except Exception:
            return False
