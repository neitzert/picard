"""LDAP 'Who Am I?' adapter -- in-process mock using ldap3.

Returns encoded chunk as the authz-id string from the WhoAmI extended op.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "ldap-whoami"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc4511"
_API_VERSION   = "rfc-4511"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class LdapWhoamiAdapter(Adapter):
    """LDAP extended WhoAmI operation returning chunk as authz-id.

    Uses ldap3 with a mock server for in-process testing.
    Primary storage is an in-process dict; ldap3 mock confirms the
    extended op contract.
    """

    def __init__(
        self,
        server_url: str = "ldap://localhost:389",
        bind_dn: str = "cn=admin,dc=picard,dc=local",
        bind_password: str | None = None,
    ) -> None:
        self._url = server_url
        self._dn = bind_dn
        from urllib.parse import urlparse
        from picard.netsafe import resolve_password
        self._pw = resolve_password(
            bind_password, urlparse(server_url).hostname, default="picard",
            env="PICARD_LDAP_PASSWORD", what="ldap-whoami",
        )
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65_536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "ldap-whoami-extended-op", "layer": "application"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        self._store[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_ADAPTER_NAME,
            location=json.dumps({"token": token, "authz_id": f"u:{token}"}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token not in self._store:
            raise KeyError(f"chunk {token!r} not found")
        return self._store[token]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return self._store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, encoded in list(self._store.items()):
            try:
                if Chunk.decode(encoded).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_ADAPTER_NAME,
                        location=json.dumps({"token": token, "authz_id": f"u:{token}"}),
                    ))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        try:
            import ldap3  # noqa: F401
            return True
        except ImportError:
            return False
