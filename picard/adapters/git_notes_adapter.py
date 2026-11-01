"""
GitNotesAdapter -- stores PICARD chunks as Git note objects.

Git notes attach arbitrary text to git objects without changing their hash.
Notes live in refs/notes/picard and are visible via `git log --notes=picard`.
Each chunk creates an empty blob and attaches the encoded chunk as a note.

Source: https://git-scm.com/docs/git-notes
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "git-notes"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://git-scm.com/docs/git-notes"
_API_VERSION   = "git-2.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6473987bc8a885d8"
_AUTH_TYPE     = "none"


async def _run(args: list[str], cwd: str, stdin: bytes | None = None) -> tuple[int, bytes, bytes]:
    proc = await asyncio.create_subprocess_exec(
        *args,
        cwd=cwd,
        stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate(input=stdin)
    return proc.returncode, stdout, stderr


@register_adapter
class GitNotesAdapter(Adapter):
    """Stores PICARD chunks as Git notes in refs/notes/picard."""

    def __init__(self, repo_path: str = ".") -> None:
        self._repo = repo_path

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "git-notes"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        rc, out, _ = await _run(
            ["git", "hash-object", "-w", "--stdin"],
            self._repo, stdin=b"",
        )
        if rc != 0:
            raise RuntimeError(f"git hash-object failed (rc={rc})")
        blob_sha = out.decode().strip()
        rc2, _, err = await _run(
            ["git", "notes", "--ref", "picard", "add", "-m", encoded_chunk, blob_sha],
            self._repo,
        )
        if rc2 != 0:
            raise RuntimeError(f"git notes add failed: {err.decode()[:200]}")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"blob_sha": blob_sha}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        blob_sha = json.loads(ref.location)["blob_sha"]
        rc, out, _ = await _run(
            ["git", "notes", "--ref", "picard", "show", blob_sha],
            self._repo,
        )
        if rc != 0:
            return ""
        return out.decode().strip()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        blob_sha = json.loads(ref.location)["blob_sha"]
        rc, _, _ = await _run(
            ["git", "notes", "--ref", "picard", "remove", blob_sha],
            self._repo,
        )
        return rc == 0

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        rc, out, _ = await _run(["git", "notes", "--ref", "picard", "list"], self._repo)
        if rc != 0:
            return []
        refs = []
        for line in out.decode().splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            blob_sha = parts[1]
            rc2, content_out, _ = await _run(
                ["git", "notes", "--ref", "picard", "show", blob_sha],
                self._repo,
            )
            if rc2 == 0 and manifest_id in content_out.decode():
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"blob_sha": blob_sha})))
        return refs

    async def health_check(self) -> bool:
        try:
            rc, _, _ = await _run(["git", "--version"], self._repo)
            return rc == 0
        except Exception:
            return False

    async def close(self) -> None:
        pass
