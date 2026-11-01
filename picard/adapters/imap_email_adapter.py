"""IMAP email adapter -- stores chunks as email messages in a mailbox.

write_chunk sends an email via SMTP and stores its Message-ID.
read_chunk retrieves the message via IMAP FETCH.
list_chunks searches via IMAP SEARCH for messages tagged with manifest_id.

Requires: stdlib imaplib + smtplib, IMAP/SMTP credentials.
"""
from __future__ import annotations

import asyncio
import email
import imaplib
import json
import smtplib
import uuid
from email.mime.text import MIMEText
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "imap-email"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc9051"
_API_VERSION   = "rfc-9051"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ImapEmailAdapter(Adapter):

    def __init__(
        self,
        *,
        imap_host: str = "",
        imap_port: int = 993,
        smtp_host: str = "",
        smtp_port: int = 587,
        username: str = "",
        password: str = "",
        mailbox: str = "INBOX",
    ) -> None:
        self._imap_host = imap_host
        self._imap_port = imap_port
        self._smtp_host = smtp_host or imap_host
        self._smtp_port = smtp_port
        self._username = username
        self._password = password
        self._mailbox = mailbox

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "stdlib,imap-credentials", "substrate": "imap-email-body"},
        )

    def _imap_connect(self):
        conn = imaplib.IMAP4_SSL(self._imap_host, self._imap_port)
        conn.login(self._username, self._password)
        conn.select(self._mailbox)
        return conn

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _send():
            msg = MIMEText(encoded_chunk)
            msg["Subject"] = f"picard-{token}"
            msg["From"] = self._username
            msg["To"] = self._username
            msg["X-Picard-Token"] = token
            msg["X-Picard-Manifest"] = manifest_id
            message_id = f"<picard-{token}@picard.local>"
            msg["Message-ID"] = message_id
            with smtplib.SMTP(self._smtp_host, self._smtp_port) as s:
                s.starttls()
                s.login(self._username, self._password)
                s.send_message(msg)
            return message_id

        message_id = await asyncio.to_thread(_send)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"message_id": message_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)

        def _fetch():
            conn = self._imap_connect()
            typ, data = conn.search(None, f'HEADER Message-ID "{loc["message_id"]}"')
            conn.logout()
            if not data[0]:
                raise KeyError(f"message {loc['message_id']} not found")
            uid = data[0].split()[0]
            conn2 = self._imap_connect()
            _, msg_data = conn2.fetch(uid, "(RFC822)")
            conn2.logout()
            msg = email.message_from_bytes(msg_data[0][1])
            return msg.get_payload()

        return await asyncio.to_thread(_fetch)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)

        def _delete():
            conn = self._imap_connect()
            typ, data = conn.search(None, f'HEADER Message-ID "{loc["message_id"]}"')
            if not data[0]:
                conn.logout()
                return False
            uid = data[0].split()[0]
            conn.store(uid, "+FLAGS", "\\Deleted")
            conn.expunge()
            conn.logout()
            return True

        return await asyncio.to_thread(_delete)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        def _list():
            conn = self._imap_connect()
            typ, data = conn.search(None, f'HEADER X-Picard-Manifest "{manifest_id}"')
            conn.logout()
            return data[0].split() if data[0] else []

        uids = await asyncio.to_thread(_list)
        refs = []
        for uid in uids:
            def _fetch_headers(uid=uid):
                conn = self._imap_connect()
                _, msg_data = conn.fetch(uid, "(RFC822.HEADER)")
                conn.logout()
                msg = email.message_from_bytes(msg_data[0][1])
                return msg.get("Message-ID", ""), msg.get("X-Picard-Token", "")
            message_id, token = await asyncio.to_thread(_fetch_headers)
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"message_id": message_id, "token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            def _check():
                conn = imaplib.IMAP4_SSL(self._imap_host, self._imap_port)
                conn.login(self._username, self._password)
                conn.logout()
                return True
            return await asyncio.to_thread(_check)
        except Exception:
            return False
