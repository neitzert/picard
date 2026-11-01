"""NNTP Usenet article adapter -- stores chunks as newsgroup articles.

write_chunk posts an article to a newsgroup with chunk as body.
read_chunk retrieves the article by Message-ID via NNTP ARTICLE.
list_chunks searches articles by subject prefix using OVER.

Uses a minimal asyncio NNTP client instead of stdlib nntplib
(deprecated in 3.11, removed in 3.13).
"""
from __future__ import annotations

import asyncio
import json
import ssl as _ssl
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nntp-article"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc3977"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class _NNTP:
    """Minimal async NNTP client (RFC 3977)."""

    def __init__(self, host: str, port: int = 119, use_ssl: bool = False) -> None:
        self._host = host
        self._port = port
        self._use_ssl = use_ssl
        self._r: asyncio.StreamReader | None = None
        self._w: asyncio.StreamWriter | None = None

    async def connect(self) -> None:
        ctx = _ssl.create_default_context() if self._use_ssl else None
        self._r, self._w = await asyncio.open_connection(
            self._host, self._port, ssl=ctx
        )
        greeting = await self._readline()
        if not greeting.startswith(("200", "201")):
            raise OSError(f"NNTP greeting error: {greeting}")

    async def _readline(self) -> str:
        assert self._r
        line = await self._r.readline()
        return line.decode(errors="replace").rstrip("\r\n")

    async def _cmd(self, cmd: str) -> str:
        assert self._w
        self._w.write((cmd + "\r\n").encode())
        await self._w.drain()
        return await self._readline()

    async def login(self, user: str, password: str) -> None:
        resp = await self._cmd(f"AUTHINFO USER {user}")
        if resp.startswith("381"):
            resp = await self._cmd(f"AUTHINFO PASS {password}")
        if not resp.startswith("281"):
            raise PermissionError(f"NNTP auth failed: {resp}")

    async def post(self, article: bytes) -> None:
        resp = await self._cmd("POST")
        if not resp.startswith("340"):
            raise OSError(f"NNTP POST not allowed: {resp}")
        assert self._w
        for line in article.replace(b"\r\n", b"\n").split(b"\n"):
            if line.startswith(b"."):
                line = b"." + line
            self._w.write(line + b"\r\n")
        self._w.write(b".\r\n")
        await self._w.drain()
        resp = await self._readline()
        if not resp.startswith("240"):
            raise OSError(f"NNTP POST failed: {resp}")

    async def article(self, message_id: str) -> list[str]:
        resp = await self._cmd(f"ARTICLE {message_id}")
        if not resp.startswith("220"):
            raise KeyError(f"article not found: {resp}")
        lines = []
        while True:
            line = await self._readline()
            if line == ".":
                break
            lines.append(line[1:] if line.startswith("..") else line)
        return lines

    async def group(self, name: str) -> tuple[int, int, int]:
        resp = await self._cmd(f"GROUP {name}")
        if not resp.startswith("211"):
            raise KeyError(f"GROUP failed: {resp}")
        parts = resp.split()
        return int(parts[1]), int(parts[2]), int(parts[3])

    async def over(self, first: int, last: int) -> list[dict]:
        resp = await self._cmd(f"OVER {first}-{last}")
        if not resp.startswith("224"):
            return []
        overviews: list[dict] = []
        while True:
            line = await self._readline()
            if line == ".":
                break
            parts = line.split("\t")
            if len(parts) >= 5:
                overviews.append({
                    "subject": parts[1] if len(parts) > 1 else "",
                    "message-id": parts[4] if len(parts) > 4 else "",
                })
        return overviews

    async def quit(self) -> None:
        try:
            await self._cmd("QUIT")
        except Exception:
            pass
        finally:
            if self._w:
                self._w.close()
                try:
                    await self._w.wait_closed()
                except Exception:
                    pass


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NntpArticleAdapter(Adapter):

    def __init__(
        self,
        *,
        nntp_host: str = "",
        nntp_port: int = 119,
        username: str = "",
        password: str = "",
        group: str = "alt.test",
        use_ssl: bool = False,
    ) -> None:
        self._host = nntp_host
        self._port = nntp_port
        self._username = username
        self._password = password
        self._group = group
        self._use_ssl = use_ssl

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "nntp-credentials", "substrate": "nntp-usenet-article"},
        )

    async def _connect(self) -> _NNTP:
        conn = _NNTP(self._host, self._port, self._use_ssl)
        await conn.connect()
        if self._username:
            await conn.login(self._username, self._password)
        return conn

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        message_id = f"<picard-{token}@picard.local>"
        article = (
            f"From: picard@picard.local\r\n"
            f"Newsgroups: {self._group}\r\n"
            f"Subject: picard-{manifest_id}-{token}\r\n"
            f"Message-ID: {message_id}\r\n"
            f"X-Picard-Manifest: {manifest_id}\r\n"
            f"\r\n"
            f"{encoded_chunk}\r\n"
        ).encode()
        conn = await self._connect()
        try:
            await conn.post(article)
        finally:
            await conn.quit()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"message_id": message_id, "token": token}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        conn = await self._connect()
        try:
            lines = await conn.article(loc["message_id"])
        finally:
            await conn.quit()
        body_start = next((i for i, l in enumerate(lines) if l == ""), len(lines))
        return "\n".join(lines[body_start + 1:]).strip()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True  # NNTP has no delete command

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard-{manifest_id}-"
        conn = await self._connect()
        try:
            count, first, last = await conn.group(self._group)
            overviews = await conn.over(first, last)
        finally:
            await conn.quit()
        refs = []
        for ov in overviews:
            if ov.get("subject", "").startswith(prefix):
                token = ov["subject"][len(prefix):]
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"message_id": ov["message-id"], "token": token}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._host:
            return False
        try:
            conn = await self._connect()
            await conn.quit()
            return True
        except Exception:
            return False
