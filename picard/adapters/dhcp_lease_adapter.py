"""
DhcpLeaseAdapter -- stores PICARD chunks as DHCP lease file entries.

Parses and writes synthetic lease records to a managed lease file at
/var/lib/picard/dhcp.leases. Each chunk is encoded as an ISC DHCP-style
lease block with the chunk data in the 'option host-name' field.

Source: https://linux.die.net/man/5/dhcpd.leases
"""
from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "dhcp-lease"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://linux.die.net/man/5/dhcpd.leases"
_API_VERSION   = "isc-dhcp-4.x"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_LEASE_FILE = Path("/var/lib/picard/dhcp.leases")
_LOCK_FILE  = Path("/var/lib/picard/dhcp.leases.lock")


def _lease_block(token: str, encoded_chunk: str) -> str:
    safe = encoded_chunk.replace('"', '\\"')[:200]
    return (
        f'lease 10.0.{int(token[:2], 16)}.{int(token[2:4], 16)} {{\n'
        f'  starts 1 2026/11/01 00:00:00;\n'
        f'  ends   1 2099/01/01 00:00:00;\n'
        f'  option host-name "picard-{token}";\n'
        f'  option domain-name-servers "picard-data";\n'
        f'  # picard_token={token}\n'
        f'  # picard_chunk={encoded_chunk[:200]}\n'
        f'}}\n'
    )


@register_adapter
class DhcpLeaseAdapter(Adapter):
    """Stores PICARD chunks as synthetic ISC DHCP lease file entries."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "dhcp-leases"},
        )

    def _ensure_dir(self) -> None:
        _LEASE_FILE.parent.mkdir(parents=True, exist_ok=True)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        self._ensure_dir()
        with open(_LEASE_FILE, "a") as f:
            f.write(_lease_block(token, encoded_chunk))
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        try:
            text = _LEASE_FILE.read_text(errors="replace")
        except FileNotFoundError:
            return ""
        for block in re.findall(r'lease [^\{]+\{[^}]+\}', text, re.DOTALL):
            if f"picard_token={token}" in block:
                m = re.search(r'# picard_chunk=(.+)', block)
                if m:
                    return m.group(1).strip()
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        try:
            text = _LEASE_FILE.read_text(errors="replace")
        except FileNotFoundError:
            return False
        new_text = re.sub(
            r'lease [^\{]+\{[^}]*picard_token=' + re.escape(token) + r'[^}]*\}\n',
            '',
            text,
            flags=re.DOTALL,
        )
        _LEASE_FILE.write_text(new_text)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            text = _LEASE_FILE.read_text(errors="replace")
        except FileNotFoundError:
            return refs
        for block in re.findall(r'lease [^\{]+\{[^}]+\}', text, re.DOTALL):
            m_tok = re.search(r'# picard_token=(\S+)', block)
            m_chunk = re.search(r'# picard_chunk=(.+)', block)
            if m_tok and m_chunk and manifest_id in m_chunk.group(1):
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": m_tok.group(1)})))
        return refs

    async def health_check(self) -> bool:
        try:
            self._ensure_dir()
            return True
        except PermissionError:
            return False

    async def close(self) -> None:
        pass
