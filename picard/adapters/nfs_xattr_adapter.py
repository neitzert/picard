"""NFS/local extended attributes adapter.

Stores chunks as xattr user.picard.<token> on carrier files.
Works on Linux/macOS with xattr support; requires the 'xattr' package.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from typing import Sequence

if sys.platform == "win32":
    raise ImportError("nfs-xattr adapter requires Linux or macOS")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "nfs-xattr"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc7530"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_XATTR_PREFIX = "user.picard."


class NfsXattrAdapter(Adapter):
    """Extended attributes on carrier files as a storage substrate."""

    def __init__(self, storage_dir: str = "") -> None:
        self._dir = Path(storage_dir or Path.home() / ".picard" / "nfs-xattr")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=300,
            tags={"substrate": "xattr-user-namespace", "layer": "filesystem"},
        )

    def _carrier(self, token: str) -> Path:
        self._dir.mkdir(parents=True, exist_ok=True)
        p = self._dir / token
        if not p.exists():
            p.touch()
        return p

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:24]
        carrier = self._carrier(token)
        await asyncio.to_thread(
            os.setxattr, str(carrier), f"{_XATTR_PREFIX}{token}", encoded_chunk.encode()
        )
        return StoredChunkRef(
            adapter_name=_ADAPTER_NAME,
            location=json.dumps({"path": str(carrier), "token": token}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        path, token = loc["path"], loc["token"]
        raw = await asyncio.to_thread(os.getxattr, path, f"{_XATTR_PREFIX}{token}")
        return raw.decode()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        path, token = loc["path"], loc["token"]
        try:
            await asyncio.to_thread(os.removexattr, path, f"{_XATTR_PREFIX}{token}")
            return True
        except OSError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio
        refs = []
        if not self._dir.exists():
            return refs
        for carrier in self._dir.iterdir():
            if not carrier.is_file():
                continue
            try:
                attrs = await asyncio.to_thread(os.listxattr, str(carrier))
                for attr in attrs:
                    if not attr.startswith(_XATTR_PREFIX):
                        continue
                    token = attr[len(_XATTR_PREFIX):]
                    raw = await asyncio.to_thread(os.getxattr, str(carrier), attr)
                    encoded = raw.decode()
                    if Chunk.decode(encoded).manifest_id == manifest_id:
                        refs.append(StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=json.dumps({"path": str(carrier), "token": token}),
                        ))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            test = self._dir / ".health"
            test.touch()
            os.setxattr(str(test), "user.picard.health", b"1")
            os.removexattr(str(test), "user.picard.health")
            test.unlink(missing_ok=True)
            return True
        except Exception:
            return False
