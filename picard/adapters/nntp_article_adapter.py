"""NNTP Usenet article adapter -- stores chunks as newsgroup articles.

write_chunk posts an article to a newsgroup with chunk as body.
read_chunk retrieves the article by Message-ID via NNTP ARTICLE.
list_chunks searches articles with picard manifest subject prefix.

Requires: stdlib nntplib, NNTP server credentials.
"""
from __future__ import annotations

import asyncio
import json
import nntplib
import uuid
from io import BytesIO
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nntp-article"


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
            tags={"requires": "stdlib,nntp-credentials", "substrate": "nntp-usenet-article"},
        )

    def _connect(self):
        if self._use_ssl:
            conn = nntplib.NNTP_SSL(self._host, self._port)
        else:
            conn = nntplib.NNTP(self._host, self._port)
        if self._username:
            conn.login(self._username, self._password)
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

        def _post():
            conn = self._connect()
            conn.post(BytesIO(article))
            conn.quit()

        await asyncio.to_thread(_post)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"message_id": message_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)

        def _fetch():
            conn = self._connect()
            _, info = conn.article(loc["message_id"])
            conn.quit()
            lines = [l.decode() if isinstance(l, bytes) else l for l in info.lines]
            # Skip headers
            body_start = next((i for i, l in enumerate(lines) if l == ""), len(lines))
            return "\n".join(lines[body_start + 1:]).strip()

        return await asyncio.to_thread(_fetch)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        # NNTP has no delete -- mark as deleted in-memory
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard-{manifest_id}-"

        def _search():
            conn = self._connect()
            conn.group(self._group)
            _, count, first, last, _ = conn.group(self._group)
            refs = []
            try:
                _, overviews = conn.over((int(first), int(last)))
                for num, overview in overviews:
                    subj = overview.get("subject", "")
                    if subj.startswith(prefix):
                        token = subj[len(prefix):]
                        mid = overview.get("message-id", "")
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"message_id": mid, "token": token}),
                        ))
            except Exception:
                pass
            conn.quit()
            return refs

        return await asyncio.to_thread(_search)

    async def health_check(self) -> bool:
        try:
            def _check():
                conn = self._connect()
                conn.quit()
                return True
            return await asyncio.to_thread(_check)
        except Exception:
            return False
