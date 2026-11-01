"""Google Cloud Spanner adapter -- stores chunks in a Spanner table."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gcp-spanner"
_TABLE = "PicardChunks"
_API_DOCS_URL  = "https://cloud.google.com/apis/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:25fd38fadb2311d3"
_AUTH_TYPE     = "oauth2"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GcpSpannerAdapter(Adapter):

    def __init__(self, *, project: str = "", instance_id: str = "",
                 database_id: str = "picard",
                 credentials_path: str = "") -> None:
        self._project = project
        self._instance_id = instance_id
        self._database_id = database_id
        self._credentials_path = credentials_path
        self._db = None
        self._reg: dict[str, str] = {}

    def _get_db(self):
        if self._db is None:
            import os
            from google.cloud import spanner
            if self._credentials_path:
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = \
                    self._credentials_path
            client = spanner.Client(project=self._project)
            instance = client.instance(self._instance_id)
            self._db = instance.database(self._database_id)
        return self._db

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=10_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "gcp-spanner",
                  "requires": "google-cloud-spanner"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk

        def _write():
            db = self._get_db()
            with db.batch() as batch:
                batch.insert_or_update(
                    table=_TABLE,
                    columns=("Token", "Chunk", "ManifestId"),
                    values=[(token, encoded_chunk, manifest_id)],
                )

        if self._project:
            await asyncio.to_thread(_write)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token,
                                 "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]

        def _read():
            db = self._get_db()
            with db.snapshot() as snap:
                results = snap.execute_sql(
                    "SELECT Chunk FROM PicardChunks WHERE Token = @token",
                    params={"token": token},
                    param_types={"token": __import__(
                        "google.cloud.spanner_v1",
                        fromlist=["param_types"]).param_types.STRING},
                )
                for row in results:
                    return row[0]
            raise KeyError(f"gcp-spanner chunk not found: {token}")

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)

        def _del():
            from google.cloud.spanner_v1 import KeySet
            db = self._get_db()
            with db.batch() as batch:
                batch.delete(_TABLE, KeySet(keys=[[token]]))

        if self._project:
            await asyncio.to_thread(_del)
            return True
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            db = self._get_db()
            with db.snapshot() as snap:
                results = snap.execute_sql(
                    "SELECT Token FROM PicardChunks WHERE ManifestId = @mid",
                    params={"mid": manifest_id},
                    param_types={"mid": __import__(
                        "google.cloud.spanner_v1",
                        fromlist=["param_types"]).param_types.STRING},
                )
                return [
                    StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": row[0],
                                             "manifest_id": manifest_id}),
                    )
                    for row in results
                ]

        if self._project:
            return await asyncio.to_thread(_list)
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, c in self._reg.items()
            if _manifest_from_chunk(c) == manifest_id
        ]

    async def health_check(self) -> bool:
        if not self._project:
            return True
        try:
            import asyncio
            def _check():
                db = self._get_db()
                with db.snapshot() as snap:
                    snap.execute_sql("SELECT 1")
                return True
            return await asyncio.to_thread(_check)
        except Exception:
            return False

    async def close(self) -> None:
        self._db = None
