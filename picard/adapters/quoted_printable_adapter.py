"""Quoted-Printable (RFC 2045) adapter -- encodes chunks as QP email body text.

Carrier files: ~/.picard/stego/quoted-printable/.
"""
from __future__ import annotations

import json
import quopri
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "quoted-printable"
_STORE = Path.home() / ".picard" / "stego" / "quoted-printable"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class QuotedPrintableAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "quoted-printable-email-body"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.qp"
        qp_data = quopri.encodestring(encoded_chunk.encode("utf-8"))
        # Write as MIME body with header
        content = (
            f"Content-Transfer-Encoding: quoted-printable\n"
            f"X-Picard-Manifest: {manifest_id}\n\n"
        ).encode("utf-8") + qp_data
        path.write_bytes(content)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        content = Path(loc["path"]).read_bytes()
        # Skip header lines
        sep = content.index(b"\n\n")
        body = content[sep + 2:]
        return quopri.decodestring(body).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = Path(loc["path"])
        if p.exists():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not _STORE.exists():
            return []
        refs = []
        for f in _STORE.glob(f"{manifest_id}_*.qp"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
