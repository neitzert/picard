"""Terraform Cloud workspace variable adapter -- stores chunks as workspace variables.

Uses the Terraform Cloud REST API to create/read/delete workspace variables.
Env vars are readable (not encrypted) when created without sensitive=true.

Requires: aiohttp
Env: TFC_TOKEN (Terraform Cloud API token)
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://app.terraform.io/api/v2"
_API_DOCS_URL  = "https://developer.hashicorp.com/terraform/cloud-docs/api-docs"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:832165a524e7b8bb"
_AUTH_TYPE     = "bearer"
_NAME = "terraform-cloud-var"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class TerraformCloudVarAdapter(Adapter):
    """Scatter chunks as Terraform Cloud workspace environment variables."""

    def __init__(
        self,
        token: str = "",
        workspace_id: str = "",
        *,
        api_url: str = _API,
    ) -> None:
        self._token = token or os.environ.get("TFC_TOKEN", "")
        self._workspace_id = workspace_id
        self._api = api_url.rstrip("/")
        self._session = None

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/vnd.api+json",
        }

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _var_url(self, var_id: str = "") -> str:
        if var_id:
            return f"{self._api}/vars/{var_id}"
        return f"{self._api}/workspaces/{self._workspace_id}/vars"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=256_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,tfc-token", "substrate": "terraform-cloud-vars"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8]}_{uuid.uuid4().hex[:8]}"
        payload = {
            "data": {
                "type": "vars",
                "attributes": {
                    "key": key,
                    "value": encoded_chunk,
                    "category": "env",
                    "sensitive": False,
                    "description": f"PICARD chunk manifest={mid}",
                },
                "relationships": {
                    "workspace": {"data": {"type": "workspaces", "id": self._workspace_id}}
                },
            }
        }
        sess = await self._sess()
        async with sess.post(self._var_url(), json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        var_id = data["data"]["id"]
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"id": var_id, "key": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._var_url(loc["id"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["data"]["attributes"]["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._var_url(loc["id"])) as resp:
            return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8]}_"
        sess = await self._sess()
        async with sess.get(self._var_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for item in data.get("data", []):
            key = item["attributes"].get("key", "")
            if key.startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({
                        "id": item["id"],
                        "key": key,
                        "manifest": manifest_id,
                    }),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._workspace_id:
            return False
        try:
            sess = await self._sess()
            async with sess.get(
                f"{self._api}/workspaces/{self._workspace_id}"
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
