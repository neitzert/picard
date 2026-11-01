"""Podman container label adapter -- stores chunks as container labels via podman.sock.

Container labels are key/value string metadata attached to containers or images.
Labels persist for the container's lifetime. This adapter creates/inspects
lightweight 'picard-chunk' containers that exist solely to hold label data.

Uses podman REST API via unix socket (rootless: /run/user/$UID/podman/podman.sock).

Requires: podman with REST API enabled, aiohttp
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "podman-label"
_API_DOCS_URL  = "https://docs.podman.io/en/latest/_static/api.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:71bf90935fc231d2"
_AUTH_TYPE     = "none"
_LABEL_KEY = "picard.chunk"
_MANIFEST_KEY = "picard.manifest"
_IMAGE = "busybox:latest"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class PodmanLabelAdapter(Adapter):
    """Scatter chunks as labels on stopped Podman containers."""

    def __init__(
        self,
        socket_path: str = "",
        image: str = _IMAGE,
    ) -> None:
        uid = os.getuid() if hasattr(os, "getuid") else 0
        self._sock = socket_path or os.environ.get(
            "PODMAN_SOCKET",
            f"/run/user/{uid}/podman/podman.sock",
        )
        self._image = image
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            connector = aiohttp.UnixConnector(path=self._sock)
            self._session = aiohttp.ClientSession(connector=connector)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "podman,aiohttp", "substrate": "podman-container-label"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        name = f"picard-{mid[:8]}-{uuid.uuid4().hex[:8]}"
        sess = await self._sess()
        body = {
            "image": self._image,
            "name": name,
            "labels": {
                _LABEL_KEY: encoded_chunk,
                _MANIFEST_KEY: mid,
            },
            "command": ["true"],
        }
        async with sess.post("http://d/v4.0.0/libpod/containers/create", json=body) as resp:
            resp.raise_for_status()
            data = await resp.json()
        cid = data["Id"]
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"id": cid, "name": name, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(
            f"http://d/v4.0.0/libpod/containers/{loc['id']}/json"
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        labels = data.get("Config", {}).get("Labels", {})
        chunk = labels.get(_LABEL_KEY)
        if chunk is None:
            raise KeyError(f"No chunk label on container {loc['id']}")
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(
            f"http://d/v4.0.0/libpod/containers/{loc['id']}",
            params={"force": True},
        ) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        sess = await self._sess()
        filters = json.dumps({"label": [f"{_MANIFEST_KEY}={manifest_id}"]})
        async with sess.get(
            "http://d/v4.0.0/libpod/containers/json",
            params={"all": True, "filters": filters},
        ) as resp:
            if resp.status == 404:
                return []
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for ctr in data if isinstance(data, list) else []:
            cid = ctr.get("Id", "")
            name = (ctr.get("Names") or [""])[0].lstrip("/")
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"id": cid, "name": name, "manifest": manifest_id}),
            ))
        return refs

    async def health_check(self) -> bool:
        if not os.path.exists(self._sock):
            return False
        try:
            sess = await self._sess()
            async with sess.get("http://d/v4.0.0/libpod/info") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
