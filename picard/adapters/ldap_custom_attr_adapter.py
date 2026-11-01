"""LDAP custom attribute adapter -- stores chunks in LDAP directory entries.

Requires: ldap3, LDAP server URL, bind credentials.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ldap-custom-attr"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc4511"
_API_VERSION   = "rfc-4511"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class LdapCustomAttrAdapter(Adapter):

    def __init__(
        self,
        *,
        server_url: str = "",
        bind_dn: str = "",
        bind_password: str = "",
        search_base: str = "",
        user_dn_template: str = "cn={token},ou=picard,{base}",
    ) -> None:
        self._url = server_url
        self._bind_dn = bind_dn
        self._bind_pass = bind_password
        self._base = search_base
        self._dn_tmpl = user_dn_template
        self._reg: dict[str, str] = {}

    def _conn(self):
        from ldap3 import Server, Connection, ALL
        srv = Server(self._url, get_info=ALL)
        conn = Connection(srv, user=self._bind_dn, password=self._bind_pass, auto_bind=True)
        return conn

    def _dn(self, token: str) -> str:
        return self._dn_tmpl.format(token=token, base=self._base)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "ldap-directory-entry", "requires": "ldap-server"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        dn = self._dn(token)

        def _write():
            conn = self._conn()
            conn.add(dn, object_class=["inetOrgPerson", "top"], attributes={
                "cn": token,
                "sn": "picard",
                "description": encoded_chunk,
                "employeeNumber": manifest_id,
            })
            conn.unbind()

        await asyncio.to_thread(_write)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "dn": dn, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import asyncio

        def _read():
            conn = self._conn()
            conn.search(loc["dn"], "(objectClass=*)", attributes=["description"])
            entries = conn.entries
            conn.unbind()
            return entries

        entries = await asyncio.to_thread(_read)
        if not entries:
            raise KeyError(f"ldap-custom-attr chunk not found: {token}")
        desc = entries[0]["description"].value
        if isinstance(desc, list):
            desc = desc[0]
        self._reg[token] = str(desc)
        return str(desc)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        import asyncio

        def _del():
            conn = self._conn()
            result = conn.delete(loc["dn"])
            conn.unbind()
            return result

        return await asyncio.to_thread(_del)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._url or not self._base:
            return []
        import asyncio

        def _list():
            conn = self._conn()
            conn.search(
                self._base,
                f"(employeeNumber={manifest_id})",
                attributes=["cn", "employeeNumber"],
            )
            entries = list(conn.entries)
            conn.unbind()
            return entries

        try:
            entries = await asyncio.to_thread(_list)
        except Exception:
            return []
        refs = []
        for entry in entries:
            token = str(entry["cn"].value)
            dn = entry.entry_dn
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": token, "dn": dn, "manifest": manifest_id}),
            ))
        return refs

    async def health_check(self) -> bool:
        if not self._url:
            return False
        try:
            import asyncio
            result = await asyncio.to_thread(self._conn)
            result.unbind()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
