"""
EfiVariableAdapter -- stores PICARD chunks as EFI NVRAM variables.

EFI variables are persistent key-value pairs stored in NVRAM. On Linux they
appear under /sys/firmware/efi/efivars/. Each variable is a 4-byte attribute
field followed by the data. Writing requires root or an efivarfs mount.

Source: https://uefi.org/sites/default/files/resources/UEFI_Spec_2_10_Aug29.pdf
"""
from __future__ import annotations

import json
import os
import struct
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("efi_variable_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "efi-variable"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://uefi.org/sites/default/files/resources/UEFI_Spec_2_10_Aug29.pdf"
_API_VERSION   = "UEFI-2.10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_EFIVAR_DIR = "/sys/firmware/efi/efivars"
_GUID       = "f5a8bad5-1522-4c69-a7f1-d9d1e0dd2de5"
_ATTRS      = struct.pack("<I", 0x7)  # NV + BS + RT


@register_adapter
class EfiVariableAdapter(Adapter):
    """Stores PICARD chunks as EFI NVRAM variables (requires root + efivarfs)."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=32768, persistent=True,
            ordered=False, rate_limit_per_min=5,
            tags={"substrate": "efi-nvram", "requires_root": "true"},
        )

    def _var_path(self, token: str) -> str:
        short = token[:8]
        return os.path.join(_EFIVAR_DIR, f"picard-{short}-{_GUID}")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not os.path.isdir(_EFIVAR_DIR):
            raise RuntimeError("efivarfs not mounted at /sys/firmware/efi/efivars")
        token = uuid.uuid4().hex
        data  = encoded_chunk.encode()
        path  = self._var_path(token)
        with open(path, "wb") as f:
            f.write(_ATTRS + data)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        path  = self._var_path(token)
        try:
            with open(path, "rb") as f:
                raw = f.read()
            return raw[4:].decode(errors="replace") if len(raw) > 4 else ""
        except FileNotFoundError:
            return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        path  = self._var_path(token)
        try:
            os.unlink(path)
            return True
        except FileNotFoundError:
            return False
        except PermissionError:
            try:
                import subprocess
                subprocess.run(["chattr", "-i", path], check=True)
                os.unlink(path)
                return True
            except Exception:
                return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        if not os.path.isdir(_EFIVAR_DIR):
            return refs
        for name in os.listdir(_EFIVAR_DIR):
            if not name.startswith("picard-") or _GUID not in name:
                continue
            token_part = name[len("picard-"):name.index("-", len("picard-"))]
            ref = StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token_part}))
            chunk = await self.read_chunk(ref)
            if manifest_id in chunk:
                refs.append(ref)
        return refs

    async def health_check(self) -> bool:
        return os.path.isdir(_EFIVAR_DIR) and os.access(_EFIVAR_DIR, os.R_OK)

    async def close(self) -> None:
        pass
