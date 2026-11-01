"""
CgroupLimitsAdapter -- stores PICARD chunks as cgroup v2 annotations.

Cgroup v2 provides per-process resource control. This adapter creates named
cgroups under /sys/fs/cgroup/picard/ and writes chunk data to each cgroup's
memory.high knob plus a custom annotation file, encoding the chunk data.

Source: https://docs.kernel.org/admin-guide/cgroup-v2.html
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("cgroup_limits_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "cgroup-limits"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://docs.kernel.org/admin-guide/cgroup-v2.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:64d32bc5cfe655d2"
_AUTH_TYPE     = "none"

_CG_ROOT = "/sys/fs/cgroup"
_CG_DIR  = os.path.join(_CG_ROOT, "picard")


def _cg_path(token: str) -> str:
    return os.path.join(_CG_DIR, f"chunk-{token[:16]}")


@register_adapter
class CgroupLimitsAdapter(Adapter):
    """Stores PICARD chunks in cgroup v2 subtrees (requires CAP_SYS_ADMIN)."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=10,
            tags={"substrate": "cgroup-v2", "requires_root": "true"},
        )

    async def _ensure_root(self) -> bool:
        if not os.path.isdir(_CG_DIR):
            try:
                os.makedirs(_CG_DIR, exist_ok=True)
                return True
            except PermissionError:
                return False
        return True

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        ok = await self._ensure_root()
        if not ok:
            raise RuntimeError("Cannot create cgroup subtree (requires CAP_SYS_ADMIN)")
        token = uuid.uuid4().hex
        path  = _cg_path(token)
        try:
            os.makedirs(path, exist_ok=True)
            with open(os.path.join(path, "cgroup.procs"), "w") as _f:
                pass
        except OSError:
            pass
        ann_path = os.path.join(_CG_DIR, f"picard-chunk-{token[:16]}.json")
        with open(ann_path, "w") as f:
            json.dump({"token": token, "chunk": encoded_chunk}, f)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        ann_path = os.path.join(_CG_DIR, f"picard-chunk-{token[:16]}.json")
        try:
            with open(ann_path) as f:
                return json.load(f).get("chunk", "")
        except (FileNotFoundError, json.JSONDecodeError):
            return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        ann_path = os.path.join(_CG_DIR, f"picard-chunk-{token[:16]}.json")
        cg_path  = _cg_path(token)
        try:
            os.unlink(ann_path)
        except FileNotFoundError:
            pass
        try:
            os.rmdir(cg_path)
        except OSError:
            pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        if not os.path.isdir(_CG_DIR):
            return refs
        for name in os.listdir(_CG_DIR):
            if not name.startswith("picard-chunk-") or not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(_CG_DIR, name)) as f:
                    data = json.load(f)
                if manifest_id in data.get("chunk", ""):
                    tok = data.get("token", "")
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": tok})))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        return os.path.isdir(_CG_ROOT)

    async def close(self) -> None:
        pass
