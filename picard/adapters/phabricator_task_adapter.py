"""phabricator-task adapter -- stores chunks in Phabricator Maniphest task descriptions.

Requires: aiohttp
Credentials: PHABRICATOR_TOKEN, PHABRICATOR_BASE_URL
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "phabricator-task"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class PhabricatorTaskAdapter(Adapter):
    """Store chunks in Phabricator Maniphest task descriptions via Conduit API."""

    def __init__(
        self,
        *,
        token: str = "",
        base_url: str = "",
    ) -> None:
        self._token = token or os.getenv("PHABRICATOR_TOKEN", "")
        self._base = (base_url or os.getenv("PHABRICATOR_BASE_URL", "")).rstrip("/")

    def _api_url(self, method: str) -> str:
        return f"{self._base}/api/{method}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=64 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "phabricator", "type": "devtool"},
        )

    async def _conduit(self, method: str, params: dict) -> dict:
        import aiohttp

        params["__conduit__"] = {"token": self._token}
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self._api_url(method),
                data={"params": json.dumps(params), "output": "json", "__conduit__": 1},
            ) as resp:
                resp.raise_for_status()
                envelope = await resp.json(content_type=None)
        if envelope.get("error_code"):
            raise RuntimeError(f"Conduit error: {envelope.get('error_info')}")
        return envelope.get("result", {})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        title = f"picard-{manifest_id}-{uuid.uuid4().hex[:8]}" if manifest_id else f"picard-{uuid.uuid4().hex[:8]}"
        description = f"picard_chunk:{encoded_chunk}"
        result = await self._conduit(
            "maniphest.createtask",
            {"title": title, "description": description},
        )
        task_id = result.get("id") or result.get("phid")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"task_id": str(task_id)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        task_id = json.loads(ref.location)["task_id"]
        result = await self._conduit("maniphest.query", {"ids": [int(task_id)]})
        tasks = list(result.values())
        if not tasks:
            raise KeyError(f"task {task_id} not found")
        description = tasks[0].get("description", "")
        if description.startswith("picard_chunk:"):
            return description[len("picard_chunk:"):]
        raise ValueError(f"unexpected description format in task {task_id}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        # Phabricator does not expose a hard-delete via Conduit; close the task instead.
        task_id = json.loads(ref.location)["task_id"]
        try:
            await self._conduit(
                "maniphest.update",
                {"id": int(task_id), "status": "resolved"},
            )
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        result = await self._conduit(
            "maniphest.query",
            {"fullTextSearch": f"picard-{manifest_id}"},
        )
        refs = []
        for phid, task in result.items():
            desc = task.get("description", "")
            if desc.startswith("picard_chunk:") and manifest_id in task.get("title", ""):
                refs.append(
                    StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"task_id": str(task.get("id", phid))}),
                    )
                )
        return refs

    async def health_check(self) -> bool:
        try:
            await self._conduit("conduit.ping", {})
            return True
        except Exception:
            return False
