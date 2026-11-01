"""Godot resource adapter -- stores chunks in Godot .tres text resource files.

Godot .tres files use an INI-like format. Each chunk becomes its own .tres
file with picard_token, picard_chunk, and picard_manifest properties.

No external dependencies.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "godot-resource"
_API_DOCS_URL  = "https://docs.godotengine.org/en/stable/"
_API_VERSION   = "4.x"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_TEMPLATE = """\
[gd_resource type="Resource" format=2]

[resource]
picard_token = "{token}"
picard_chunk = "{chunk}"
picard_manifest = "{manifest}"
"""


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _parse_tres(content: str) -> tuple[str, str, str]:
    token = manifest = chunk = ""
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("picard_token"):
            token = line.split("=", 1)[-1].strip().strip('"')
        elif line.startswith("picard_chunk"):
            chunk = line.split("=", 1)[-1].strip().strip('"')
        elif line.startswith("picard_manifest"):
            manifest = line.split("=", 1)[-1].strip().strip('"')
    return token, manifest, chunk


class GodotResourceAdapter(Adapter):
    """Stores chunks in Godot .tres text resource files."""

    def __init__(self, *, storage_dir: str = "") -> None:
        self._storage_dir = Path(storage_dir or
                                  os.path.expanduser("~/.picard/godot_resources"))
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        self._reg: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True, ordered=False,
            tags={"substrate": "godot-tres-resource"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        tres_path = self._storage_dir / f"{token}.tres"
        content = _TEMPLATE.format(token=token, chunk=encoded_chunk, manifest=manifest_id)
        tres_path.write_text(content, encoding="utf-8")
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token,
                                                    "path": str(tres_path),
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        content = Path(loc["path"]).read_text(encoding="utf-8")
        _, _, chunk = _parse_tres(content)
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            path = Path(loc["path"])
            if path.exists():
                path.unlink()
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for tres_file in self._storage_dir.glob("*.tres"):
            try:
                content = tres_file.read_text(encoding="utf-8")
                tok, mid, chunk = _parse_tres(content)
                if mid == manifest_id and tok:
                    self._reg[tok] = chunk
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "path": str(tres_file),
                                              "manifest": manifest_id})))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        return self._storage_dir.is_dir() and os.access(self._storage_dir, os.W_OK)

    async def close(self) -> None:
        self._reg.clear()
