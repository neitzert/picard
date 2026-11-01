"""Neptune.ai adapter -- stores chunks as run metadata fields.

Requires: neptune
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "neptune-metadata"
_API_DOCS_URL  = "https://docs.neptune.ai/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NeptuneMetadataAdapter(Adapter):

    def __init__(self, *, api_token: str = "", project: str = "") -> None:
        self._api_token = api_token
        self._project = project
        self._reg: dict[str, tuple[str, str]] = {}  # token -> (run_id, chunk)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "neptune", "type": "experiment-tracking"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _write():
            import neptune
            run = neptune.init_run(
                project=self._project,
                api_token=self._api_token or None,
                tags=[f"picard-{manifest_id}"],
            )
            run["picard/token"] = token
            run["picard/chunk"] = encoded_chunk
            run["picard/manifest_id"] = manifest_id
            run.sync()
            run_id = run["sys/id"].fetch()
            run.stop()
            return run_id

        run_id = await asyncio.to_thread(_write)
        self._reg[token] = (run_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"run_id": run_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token][1]

        def _read():
            import neptune
            run = neptune.init_run(
                with_id=loc["run_id"],
                project=self._project,
                api_token=self._api_token or None,
                mode="read-only",
            )
            chunk = run["picard/chunk"].fetch()
            run.stop()
            return chunk

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc.get("token", ""), None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            from neptune import management
            runs_table = management.get_project_runs(
                project=self._project,
                api_token=self._api_token or None,
            )
            refs = []
            for run in runs_table:
                if f"picard-{manifest_id}" in run.get("sys/tags", []):
                    token = run.get("picard/token", "")
                    run_id = run.get("sys/id", "")
                    loc = json.dumps({"run_id": run_id, "token": token})
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        try:
            import neptune  # noqa: F401
            return True
        except ImportError:
            return False
