"""HL7 FHIR R4 extension adapter -- stores chunks as FHIR extension valueString in JSON files."""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hl7-fhir-extension"
_API_DOCS_URL  = "https://www.hl7.org/fhir/http.html"
_API_VERSION   = "R4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7e2ba74c7b90cae4"
_AUTH_TYPE     = "bearer"
_EXT_URL = "https://picard.storage/chunk"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class Hl7FhirExtensionAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/hl7-fhir-extension"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            tags={"substrate": "fhir-extension-value-string", "format": "fhir-json"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.json"
        resource = {
            "resourceType": "Basic",
            "id": fid,
            "extension": [{"url": _EXT_URL, "valueString": encoded_chunk}],
        }
        path.write_text(json.dumps(resource, indent=2), encoding="utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(json.loads(ref.location)["path"])
        resource = json.loads(path.read_text(encoding="utf-8"))
        for ext in resource.get("extension", []):
            if ext.get("url") == _EXT_URL:
                return ext["valueString"]
        raise KeyError("picard extension not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.json"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
