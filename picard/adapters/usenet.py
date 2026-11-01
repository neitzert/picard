"""Usenet/NNTP adapter — stores chunks as newsgroup articles.

Each chunk becomes a Usenet article posted to a configured newsgroup.
Articles propagate across NNTP servers and persist according to server
retention policy.

Uses an async NNTP client (no stdlib nntplib dependency, removed in 3.13).
"""

from __future__ import annotations

import asyncio
from email.utils import formatdate
from typing import Sequence
from uuid import uuid4

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.adapters.nntp_article_adapter import _NNTP
from picard.chunker import Chunk

_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc3977"
_API_VERSION   = "rfc-3977"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class UsenetAdapter(Adapter):
    """Scatter chunks into Usenet articles via NNTP."""

    def __init__(
        self,
        host: str,
        *,
        port: int = 119,
        username: str | None = None,
        password: str | None = None,
        newsgroup: str = "alt.binaries.picard",
        use_ssl: bool = False,
        max_chunk_bytes: int = 500_000,
        from_address: str = "",
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._newsgroup = newsgroup
        self._use_ssl = use_ssl
        self._max = max_chunk_bytes
        self._from_address = from_address

    async def _connect(self) -> _NNTP:
        conn = _NNTP(self._host, self._port, self._use_ssl)
        await conn.connect()
        if self._username and self._password:
            await conn.login(self._username, self._password)
        return conn

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name="usenet",
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
        )

    def _build_article(self, encoded_chunk: str, message_id: str) -> bytes:
        chunk = Chunk.decode(encoded_chunk)
        subject = f"PCHK {chunk.manifest_id} b{chunk.block_index} c{chunk.chunk_index}"
        from_header = self._from_address or (
            f"{self._username}@{self._host}" if self._username else f"picard@{self._host}"
        )
        return (
            f"From: {from_header}\r\n"
            f"Newsgroups: {self._newsgroup}\r\n"
            f"Subject: {subject}\r\n"
            f"Message-ID: {message_id}\r\n"
            f"Date: {formatdate(usegmt=True)}\r\n"
            f"\r\n"
            f"{encoded_chunk}\r\n"
        ).encode()

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        msg_id = f"<{uuid4().hex}@picard>"
        article = self._build_article(encoded_chunk, msg_id)
        conn = await self._connect()
        try:
            await conn.post(article)
        finally:
            await conn.quit()
        return StoredChunkRef(adapter_name="usenet", location=msg_id)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        conn = await self._connect()
        try:
            lines = await conn.article(ref.location)
        finally:
            await conn.quit()
        body_start = next((i + 1 for i, l in enumerate(lines) if l == ""), 0)
        return "\n".join(lines[body_start:])

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        cancel_id = f"<{uuid4().hex}@picard>"
        from_header = self._from_address or (
            f"{self._username}@{self._host}" if self._username else f"picard@{self._host}"
        )
        cancel_article = (
            f"From: {from_header}\r\n"
            f"Newsgroups: {self._newsgroup}\r\n"
            f"Subject: cancel\r\n"
            f"Message-ID: {cancel_id}\r\n"
            f"Control: cancel {ref.location}\r\n"
            f"\r\n"
            f"Chunk removed by PICARD.\r\n"
        ).encode()
        try:
            conn = await self._connect()
            try:
                await conn.post(cancel_article)
            finally:
                await conn.quit()
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PCHK {manifest_id} "
        conn = await self._connect()
        try:
            count, first, last = await conn.group(self._newsgroup)
            overviews = await conn.over(first, last)
        finally:
            await conn.quit()
        refs = []
        for ov in overviews:
            if ov.get("subject", "").startswith(prefix):
                refs.append(StoredChunkRef(adapter_name="usenet", location=ov["message-id"]))
        return refs

    async def health_check(self) -> bool:
        try:
            conn = await self._connect()
            await conn.quit()
            return True
        except Exception:
            return False
