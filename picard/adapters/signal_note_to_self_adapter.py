"""Signal note-to-self adapter -- stores chunks via signal-cli subprocess."""
from __future__ import annotations

import json
import shutil
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "signal-note-to-self"
_API_DOCS_URL  = "https://bbernhard.github.io/signal-cli-rest-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:138c425a920398ab"
_AUTH_TYPE     = "none"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SignalNoteToSelfAdapter(Adapter):
    """Stores chunks by sending note-to-self messages via signal-cli.
    In-process registry is the primary store; signal-cli send is the commitment."""

    def __init__(self, *, account_number: str = "", cli_path: str = "signal-cli") -> None:
        self._account = account_number
        self._cli = cli_path
        self._reg: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "signal-message", "requires": "signal-cli"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._account and shutil.which(self._cli):
            import asyncio
            msg = f"PICARD:{token}:{manifest_id}\n{encoded_chunk}"
            try:
                proc = await asyncio.create_subprocess_exec(
                    self._cli, "-u", self._account, "send",
                    "-m", msg, self._account,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await asyncio.wait_for(proc.wait(), timeout=15)
            except Exception:
                pass
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]["chunk"]
        raise KeyError(f"chunk {token} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, e in self._reg.items()
            if e["manifest_id"] == manifest_id
        ]

    async def health_check(self) -> bool:
        return bool(shutil.which(self._cli))
