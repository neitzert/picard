"""Minecraft sign adapter -- stores chunks in NBT sign tile entity files.

Uses nbtlib to write standalone .nbt files encoding chunk data across 4
sign text lines (JSON Text format, each up to 384 chars).

Requires: nbtlib
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "minecraft-sign"
_MAX_LINE = 370
_API_DOCS_URL  = "https://minecraft.wiki/w/Protocol"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b9d6185e0d5b2a0f"
_AUTH_TYPE     = "none"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _chunk_to_lines(token: str, manifest_id: str, encoded_chunk: str) -> list[str]:
    header = f"{token}|{manifest_id}|"
    full = header + encoded_chunk
    lines = []
    while full and len(lines) < 4:
        lines.append(full[:_MAX_LINE])
        full = full[_MAX_LINE:]
    while len(lines) < 4:
        lines.append("")
    return lines[:4]


def _lines_to_chunk(lines: list[str]) -> tuple[str, str, str]:
    combined = "".join(lines)
    if "|" not in combined:
        return "", "", ""
    parts = combined.split("|", 2)
    if len(parts) < 3:
        return "", "", ""
    return parts[0], parts[1], parts[2]


class MinecraftSignAdapter(Adapter):
    """Stores chunks in Minecraft NBT sign tile entity files."""

    def __init__(self, *, storage_dir: str = "") -> None:
        self._storage_dir = Path(storage_dir or
                                  os.path.expanduser("~/.picard/minecraft_sign"))
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        self._reg: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=_MAX_LINE * 4 - 60,
            persistent=True, ordered=False,
            tags={"requires": "nbtlib", "substrate": "minecraft-sign-nbt"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import nbtlib
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        lines = _chunk_to_lines(token, manifest_id, encoded_chunk)
        nbt_file = self._storage_dir / f"{token}.nbt"
        sign = nbtlib.Compound({
            "id": nbtlib.String("minecraft:sign"),
            "x": nbtlib.Int(0),
            "y": nbtlib.Int(64),
            "z": nbtlib.Int(0),
            "Text1": nbtlib.String(json.dumps({"text": lines[0]})),
            "Text2": nbtlib.String(json.dumps({"text": lines[1]})),
            "Text3": nbtlib.String(json.dumps({"text": lines[2]})),
            "Text4": nbtlib.String(json.dumps({"text": lines[3]})),
        })
        nbt_data = nbtlib.File({"": sign})
        nbt_data.save(str(nbt_file))
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token,
                                                    "path": str(nbt_file),
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        import nbtlib
        nbt_data = nbtlib.load(loc["path"])
        sign = nbt_data[""]
        lines = []
        for k in ("Text1", "Text2", "Text3", "Text4"):
            text_json = str(sign.get(k, '{"text":""}'))
            try:
                lines.append(json.loads(text_json).get("text", ""))
            except Exception:
                lines.append("")
        _, _, chunk = _lines_to_chunk(lines)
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
        import nbtlib
        refs = []
        for nbt_file in self._storage_dir.glob("*.nbt"):
            try:
                nbt_data = nbtlib.load(str(nbt_file))
                sign = nbt_data[""]
                lines = []
                for k in ("Text1", "Text2", "Text3", "Text4"):
                    text_json = str(sign.get(k, '{"text":""}'))
                    try:
                        lines.append(json.loads(text_json).get("text", ""))
                    except Exception:
                        lines.append("")
                tok, mid, chunk = _lines_to_chunk(lines)
                if mid == manifest_id and tok:
                    self._reg[tok] = chunk
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "path": str(nbt_file),
                                              "manifest": manifest_id})))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import nbtlib  # noqa: F401
            return self._storage_dir.is_dir()
        except ImportError:
            return False

    async def close(self) -> None:
        self._reg.clear()
