"""ClearML adapter -- stores chunks as task parameters.

Requires: clearml
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "clearml-task"
_API_DOCS_URL  = "https://clear.ml/docs/latest/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ClearmlTaskAdapter(Adapter):

    def __init__(
        self,
        *,
        api_host: str = "",
        api_access_key: str = "",
        api_secret_key: str = "",
        project_name: str = "picard-chunks",
    ) -> None:
        self._api_host = api_host
        self._api_access_key = api_access_key
        self._api_secret_key = api_secret_key
        self._project_name = project_name
        self._reg: dict[str, tuple[str, str]] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "clearml", "type": "experiment-tracking"},
        )

    def _init_clearml(self):
        if self._api_host:
            from clearml import Task
            Task.set_credentials(
                api_host=self._api_host,
                access_key=self._api_access_key,
                secret_key=self._api_secret_key,
            )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _write():
            from clearml import Task
            self._init_clearml()
            task = Task.init(
                project_name=self._project_name,
                task_name=f"picard-{token}",
                auto_connect_frameworks=False,
                auto_connect_arg_parser=False,
            )
            task.connect({
                "token": token,
                "chunk": encoded_chunk,
                "manifest": manifest_id,
            })
            task.add_tags([f"picard-{manifest_id}"])
            task_id = task.id
            task.close()
            return task_id

        task_id = await asyncio.to_thread(_write)
        self._reg[token] = (task_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"task_id": task_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token][1]

        def _read():
            from clearml import Task
            self._init_clearml()
            task = Task.get_task(task_id=loc["task_id"])
            params = task.get_parameters()
            return params.get("General/chunk", "")

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc.get("token", ""), None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            from clearml import Task
            self._init_clearml()
            tasks = Task.query_tasks(
                project_name=self._project_name,
                tags=[f"picard-{manifest_id}"],
            )
            refs = []
            for task_id in tasks:
                task = Task.get_task(task_id=task_id)
                params = task.get_parameters()
                token = params.get("General/token", "")
                if token:
                    loc = json.dumps({"task_id": task_id, "token": token})
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        try:
            import clearml  # noqa: F401
            return True
        except ImportError:
            return False
