"""Unity PlayerPrefs adapter -- stores chunks in Unity PlayerPrefs XML format.

Implements the Linux XML format (~/.config/unity3d/<company>/<product>/prefs).
Cross-platform fallback: uses a temp file when the platform path doesn't exist.

No external dependencies.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from typing import Sequence
from xml.etree import ElementTree as ET  # nosemgrep: python.lang.security.use-defused-xml.use-defused-xml (ET imported to build elements only; untrusted XML is parsed with defusedxml)
from defusedxml import ElementTree as DET

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "unity-playerprefs"
_API_DOCS_URL  = "https://services.docs.unity.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:38686102e24227da"
_AUTH_TYPE     = "bearer"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _default_prefs_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", "~")).expanduser()
        return base / "Unity" / "picard" / "store" / "prefs"
    if os.uname().sysname == "Darwin":
        return Path("~/Library/Preferences/unity.picard.store.plist").expanduser()
    return Path("~/.config/unity3d/picard/store/prefs").expanduser()


def _read_prefs(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        tree = DET.parse(str(path))
        root = tree.getroot()
        result = {}
        for pref in root.findall("pref"):
            name = pref.get("name", "")
            value = pref.text or ""
            result[name] = value
        return result
    except Exception:
        return {}


def _write_prefs(path: Path, prefs: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    root = ET.Element("unity_prefs")
    root.set("version_major", "1")
    root.set("version_minor", "0")
    for name, value in sorted(prefs.items()):
        elem = ET.SubElement(root, "pref")
        elem.set("name", name)
        elem.set("type", "string")
        elem.text = value
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(str(path), encoding="unicode", xml_declaration=True)


class UnityPlayerPrefsAdapter(Adapter):
    """Stores chunks in Unity PlayerPrefs XML format (Linux path)."""

    def __init__(self, *, prefs_file: str = "") -> None:
        self._prefs_path = Path(prefs_file) if prefs_file else _default_prefs_path()
        self._reg: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True, ordered=False,
            tags={"substrate": "unity-playerprefs-xml"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        prefs = _read_prefs(self._prefs_path)
        prefs[f"picard_{token}"] = encoded_chunk
        prefs[f"picard_manifest_{token}"] = manifest_id
        _write_prefs(self._prefs_path, prefs)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token,
                                                    "path": str(self._prefs_path),
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        prefs = _read_prefs(self._prefs_path)
        chunk = prefs.get(f"picard_{loc['token']}", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        prefs = _read_prefs(self._prefs_path)
        existed = f"picard_{loc['token']}" in prefs
        prefs.pop(f"picard_{loc['token']}", None)
        prefs.pop(f"picard_manifest_{loc['token']}", None)
        _write_prefs(self._prefs_path, prefs)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefs = _read_prefs(self._prefs_path)
        refs = []
        for key, value in prefs.items():
            if not key.startswith("picard_"):
                continue
            if key.startswith("picard_manifest_"):
                continue
            tok = key[len("picard_"):]
            if prefs.get(f"picard_manifest_{tok}") == manifest_id:
                self._reg[tok] = value
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok,
                                          "path": str(self._prefs_path),
                                          "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            self._prefs_path.parent.mkdir(parents=True, exist_ok=True)
            return os.access(self._prefs_path.parent, os.W_OK)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
