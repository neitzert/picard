"""Railway variable adapter -- stores chunks as Railway service environment variables.

Uses the Railway GraphQL API. Variable name: PICARD_{token}.
Requires: aiohttp, an API token, project ID, environment ID, service ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "railway-variable"
_GQL = "https://backboard.railway.app/graphql/v2"
_API_DOCS_URL  = "https://docs.railway.com/reference/public-api"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3d51e8fb9cf568b5"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class RailwayVariableAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        project_id: str = "",
        environment_id: str = "",
        service_id: str = "",
    ) -> None:
        self._api_token = api_token
        self._project_id = project_id
        self._environment_id = environment_id
        self._service_id = service_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_token}",
                "Content-Type": "application/json",
            })
        return self._session

    async def _gql(self, query: str, variables: dict) -> dict:
        session = await self._get_session()
        async with session.post(_GQL, json={"query": query, "variables": variables}) as resp:
            resp.raise_for_status()
            return await resp.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,railway-api-token", "substrate": "railway-service-variable"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        var_name = f"PICARD_{token.upper()}"
        mutation = """
        mutation UpsertVariable($input: VariableUpsertInput!) {
          variableUpsert(input: $input)
        }
        """
        await self._gql(mutation, {"input": {
            "projectId": self._project_id,
            "environmentId": self._environment_id,
            "serviceId": self._service_id,
            "name": var_name,
            "value": encoded_chunk,
        }})
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "var_name": var_name, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        query = """
        query GetVariables($projectId: String!, $environmentId: String!, $serviceId: String!) {
          variables(projectId: $projectId, environmentId: $environmentId, serviceId: $serviceId)
        }
        """
        data = await self._gql(query, {
            "projectId": self._project_id,
            "environmentId": self._environment_id,
            "serviceId": self._service_id,
        })
        variables = data.get("data", {}).get("variables", {})
        chunk = variables.get(loc["var_name"], "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        mutation = """
        mutation DeleteVariable($input: VariableDeleteInput!) {
          variableDelete(input: $input)
        }
        """
        await self._gql(mutation, {"input": {
            "projectId": self._project_id,
            "environmentId": self._environment_id,
            "serviceId": self._service_id,
            "name": loc["var_name"],
        }})
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            query = """
            query GetVariables($projectId: String!, $environmentId: String!, $serviceId: String!) {
              variables(projectId: $projectId, environmentId: $environmentId, serviceId: $serviceId)
            }
            """
            data = await self._gql(query, {
                "projectId": self._project_id,
                "environmentId": self._environment_id,
                "serviceId": self._service_id,
            })
            variables = data.get("data", {}).get("variables", {})
            for name, value in variables.items():
                if not name.startswith("PICARD_"):
                    continue
                if _manifest_id_from_chunk(value) == manifest_id:
                    tok = name[len("PICARD_"):].lower()
                    if tok not in seen:
                        seen.add(tok)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"token": tok, "var_name": name,
                                                  "manifest": manifest_id}),
                        ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "var_name": f"PICARD_{token.upper()}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            data = await self._gql("query { me { id } }", {})
            return "data" in data
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
