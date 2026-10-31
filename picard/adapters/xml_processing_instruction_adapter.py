"""XML processing instruction adapter -- stores chunks as XML PIs.

XML processing instructions (<?target data?>) are valid XML nodes that
most XML parsers preserve but tools rarely inspect.
Carrier files: ~/.picard/stego/xml-pi/.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "xml-pi"
_STORE = Path.home() / ".picard" / "stego" / "xml-pi"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class XmlProcessingInstructionAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "xml-processing-instruction"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.xml"
        # Store chunk as PI target data; encode spaces as %20 to keep valid PI syntax
        safe_chunk = encoded_chunk.replace(" ", "%20")
        xml = f'<?xml version="1.0"?>\n<?picard {safe_chunk}?>\n<root/>\n'
        path.write_text(xml, encoding="utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        for line in Path(loc["path"]).read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("<?picard ") and stripped.endswith("?>"):
                safe_chunk = stripped[9:-2]
                return safe_chunk.replace("%20", " ")
        raise KeyError("chunk not found in xml pi")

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
        for f in _STORE.glob(f"{manifest_id}_*.xml"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
