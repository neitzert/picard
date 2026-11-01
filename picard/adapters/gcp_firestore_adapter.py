"""Google Cloud Firestore adapter -- stores chunks as Firestore documents."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gcp-firestore"
_COLLECTION = "picard_chunks"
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


class GcpFirestoreAdapter(Adapter):

    def __init__(self, *, project: str = "",
                 credentials_path: str = "",
                 collection: str = _COLLECTION) -> None:
        self._project = project
        self._credentials_path = credentials_path
        self._collection = collection
        self._db = None
        self._reg: dict[str, str] = {}

    def _get_db(self):
        if self._db is None:
            import os
            from google.cloud import firestore
            if self._credentials_path:
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = \
                    self._credentials_path
            kwargs: dict = {}
            if self._project:
                kwargs["project"] = self._project
            self._db = firestore.AsyncClient(**kwargs)
        return self._db

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "gcp-firestore",
                  "requires": "google-cloud-firestore"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk
        if self._project or self._credentials_path:
            db = self._get_db()
            doc_ref = db.collection(self._collection).document(token)
            await doc_ref.set({
                "chunk": encoded_chunk,
                "manifest_id": manifest_id,
                "token": token,
            })
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token,
                                 "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        db = self._get_db()
        doc = await db.collection(self._collection).document(token).get()
        if not doc.exists:
            raise KeyError(f"gcp-firestore chunk not found: {token}")
        chunk = doc.to_dict()["chunk"]
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)
        if self._project or self._credentials_path:
            db = self._get_db()
            await db.collection(self._collection).document(token).delete()
            return True
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if self._project or self._credentials_path:
            db = self._get_db()
            docs = db.collection(self._collection).where(
                "manifest_id", "==", manifest_id)
            refs = []
            async for doc in docs.stream():
                token = doc.id
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token,
                                         "manifest_id": manifest_id}),
                ))
            return refs
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, c in self._reg.items()
            if _manifest_from_chunk(c) == manifest_id
        ]

    async def health_check(self) -> bool:
        if not self._project and not self._credentials_path:
            return True
        try:
            db = self._get_db()
            await db.collection(self._collection).limit(1).get()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._db is not None:
            try:
                self._db.close()
            except Exception:
                pass
            self._db = None
