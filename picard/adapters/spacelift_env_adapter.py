"""Spacelift stack environment variable adapter -- stores chunks as stack env vars.

Uses Spacelift GraphQL API to create/read/delete stack environment variables.
Non-secret vars are fully readable.

Requires: aiohttp
Env: SPACELIFT_API_KEY_ID, SPACELIFT_API_KEY_SECRET, SPACELIFT_ENDPOINT (e.g. https://myorg.app.spacelift.io)
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "spacelift-env"
_API_DOCS_URL  = "https://docs.spacelift.io/integrations/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:37ed1f95931cf6cd"
_AUTH_TYPE     = "api-key"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


_CREATE_GQL = """
mutation CreateEnvVar($stack: ID!, $id: String!, $value: String!) {
  stackConfigAdd(stack: $stack, config: {
    id: $id, value: $value, type: ENVIRONMENT_VARIABLE, writeOnly: false
  }) { id value }
}
"""

_READ_GQL = """
query GetEnvVars($stack: ID!) {
  stack(id: $stack) {
    config { id value type writeOnly }
  }
}
"""

_DELETE_GQL = """
mutation DeleteEnvVar($stack: ID!, $id: String!) {
  stackConfigDelete(stack: $stack, config: $id) { id }
}
"""


class SpaceliftEnvAdapter(Adapter):
    """Scatter chunks as Spacelift stack environment variables."""

    def __init__(
        self,
        endpoint: str = "",
        api_key_id: str = "",
        api_key_secret: str = "",
        stack_id: str = "",
    ) -> None:
        self._endpoint = (endpoint or os.environ.get("SPACELIFT_ENDPOINT", "")).rstrip("/")
        self._key_id = api_key_id or os.environ.get("SPACELIFT_API_KEY_ID", "")
        self._key_secret = api_key_secret or os.environ.get("SPACELIFT_API_KEY_SECRET", "")
        self._stack_id = stack_id
        self._session = None
        self._jwt: str | None = None

    async def _get_jwt(self) -> str:
        if self._jwt:
            return self._jwt
        sess = await self._sess()
        async with sess.post(
            f"{self._endpoint}/graphql",
            json={
                "query": """
                mutation Login($id: ID!, $secret: String!) {
                  apiKeyUser(id: $id, secret: $secret) { jwt }
                }
                """,
                "variables": {"id": self._key_id, "secret": self._key_secret},
            },
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        self._jwt = data["data"]["apiKeyUser"]["jwt"]
        return self._jwt

    def _headers(self) -> dict:
        return {"Content-Type": "application/json"}

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    async def _gql(self, query: str, variables: dict) -> dict:
        jwt = await self._get_jwt()
        sess = await self._sess()
        async with sess.post(
            f"{self._endpoint}/graphql",
            json={"query": query, "variables": variables},
            headers={"Authorization": f"Bearer {jwt}"},
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,spacelift-api-key", "substrate": "spacelift-env"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8]}_{uuid.uuid4().hex[:8]}"
        await self._gql(_CREATE_GQL, {"stack": self._stack_id, "id": key, "value": encoded_chunk})
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"id": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        data = await self._gql(_READ_GQL, {"stack": self._stack_id})
        for cfg in data["data"]["stack"]["config"]:
            if cfg["id"] == loc["id"] and not cfg["writeOnly"]:
                return cfg["value"]
        raise KeyError(f"Env var {loc['id']} not found or write-only")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            await self._gql(_DELETE_GQL, {"stack": self._stack_id, "id": loc["id"]})
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8]}_"
        data = await self._gql(_READ_GQL, {"stack": self._stack_id})
        refs = []
        for cfg in data["data"]["stack"]["config"]:
            if cfg["id"].startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"id": cfg["id"], "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._endpoint or not self._key_id or not self._stack_id:
            return False
        try:
            await self._get_jwt()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._jwt = None
        if self._session is not None:
            await self._session.close()
            self._session = None
