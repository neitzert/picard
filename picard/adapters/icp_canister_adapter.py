"""ICP canister adapter -- stores chunks in Internet Computer canister state.

Calls a deployed PICARD canister on the Internet Computer that exposes
get/set/delete/list methods.  Defaults to local dfx network for testing.

Requires: pip install picard-store[icp]  (ic-py)
"""

from __future__ import annotations

import asyncio
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "icp-canister"
_API_DOCS_URL  = "https://internetcomputer.org/docs/current/developer-docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:766f96d77bedaf94"
_AUTH_TYPE     = "none"


class ICPCanisterAdapter(Adapter):
    """Scatter chunks into Internet Computer canister stable memory."""

    def __init__(
        self,
        *,
        canister_id: str = "",
        identity_pem: str = "",
        network: str = "local",
        replica_url: str = "",
        max_chunk_bytes: int = 2000000,
    ) -> None:
        self._canister_id = canister_id
        self._identity_pem = identity_pem
        self._network = network
        if network == "local":
            self._replica_url = replica_url or "http://127.0.0.1:4943"
        elif network == "ic":
            self._replica_url = replica_url or "https://ic0.app"
        else:
            self._replica_url = replica_url or "http://127.0.0.1:4943"
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def _agent(self):
        try:
            from ic.agent import Agent
            from ic.client import Client
            from ic.identity import Identity
        except ImportError:
            raise ImportError("ic-py required: pip install ic-py")
        client = Client(url=self._replica_url)
        if self._identity_pem:
            identity = Identity.from_pem(self._identity_pem)
        else:
            identity = Identity()
        return Agent(identity, client)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={
                "requires": "ic-py",
                "substrate": "icp-canister",
                "network": self._network,
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._canister_id:
            raise RuntimeError("canister_id is required")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        def _call():
            try:
                from ic.agent import Agent
                from ic.candid import encode, decode
                import ic.candid as candid
            except ImportError:
                raise ImportError("ic-py required")
            agent = self._agent()
            import hashlib
            chunk_id = hashlib.sha256(chunk_bytes).hexdigest()[:32]
            params = encode([
                {"type": candid.text, "value": chunk_id},
                {"type": candid.text, "value": encoded_chunk},
            ])
            result = agent.update(self._canister_id, "set", params, "")
            return chunk_id

        chunk_id = await asyncio.to_thread(_call)
        location = f"icp-canister://{self._canister_id}/{chunk_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raw = ref.location.removeprefix("icp-canister://")
        parts = raw.split("/", 1)
        canister_id = parts[0]
        chunk_id = parts[1] if len(parts) > 1 else ""

        def _query():
            try:
                from ic.agent import Agent
                from ic.candid import encode, decode
                import ic.candid as candid
            except ImportError:
                raise ImportError("ic-py required")
            agent = self._agent()
            params = encode([{"type": candid.text, "value": chunk_id}])
            result = agent.query(canister_id, "get", params, "")
            decoded = decode(result)
            if decoded:
                return decoded[0]["value"]
            raise KeyError(f"chunk {chunk_id} not found in canister {canister_id}")

        chunk = await asyncio.to_thread(_query)
        self._registry[ref.location] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
        raw = ref.location.removeprefix("icp-canister://")
        parts = raw.split("/", 1)
        canister_id = parts[0]
        chunk_id = parts[1] if len(parts) > 1 else ""

        def _delete():
            try:
                from ic.agent import Agent
                from ic.candid import encode
                import ic.candid as candid
            except ImportError:
                raise ImportError("ic-py required")
            agent = self._agent()
            params = encode([{"type": candid.text, "value": chunk_id}])
            agent.update(canister_id, "delete", params, "")

        await asyncio.to_thread(_delete)
        del self._registry[ref.location]
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        refs = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            def _ping():
                try:
                    from ic.client import Client
                except ImportError:
                    return False
                client = Client(url=self._replica_url)
                try:
                    client.status()
                    return True
                except Exception:
                    return False
            return await asyncio.to_thread(_ping)
        except Exception:
            return False
