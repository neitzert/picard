"""Snapshot governance adapter -- stores chunks in proposal body text."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API           = "https://hub.snapshot.org/graphql"
_API_DOCS_URL  = "https://docs.snapshot.org/developer-guides/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class SnapshotProposalAdapter(Adapter):
    """Store chunks as Snapshot governance proposal body text."""

    NAME = "snapshot-proposal"

    def __init__(self, snapshot_token: str = "", snapshot_space: str = "") -> None:
        self._token = snapshot_token
        self._space = snapshot_space
        self._session = None

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=16_384,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={"protocol": "snapshot", "field": "proposal.body"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._ensure_session()
        headers = {"Authorization": f"Bearer {self._token}"}
        mutation = """
        mutation CreateProposal($space: String!, $type: String!, $title: String!, $body: String!) {
          proposal(space: $space, type: $type, title: $title, body: $body) { id }
        }
        """
        payload = {
            "query": mutation,
            "variables": {
                "space": self._space,
                "type": "single-choice",
                "title": "PICARD chunk storage",
                "body": encoded_chunk,
            },
        }
        async with session.post(_API, json=payload, headers=headers) as resp:
            data = await resp.json()
        proposal_id = data.get("data", {}).get("proposal", {}).get("id", "")
        if not proposal_id:
            raise RuntimeError(f"Snapshot proposal creation failed: {data}")
        return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"space": self._space, "id": proposal_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._ensure_session()
        query = """
        query Proposal($id: String!) { proposal(id: $id) { body } }
        """
        async with session.post(_API, json={"query": query, "variables": {"id": loc["id"]}}) as resp:
            data = await resp.json()
        return data["data"]["proposal"]["body"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.post(_API, json={"query": "{ space(id: \"yam.eth\") { id } }"}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
