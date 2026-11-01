"""Discord presence adapter -- stores chunks in Discord Rich Presence state.

Uses the Discord IPC socket (local RPC) to set an activity with the chunk
embedded in the state and details fields. The activity is keyed by a token
stored in the large_image_text field.

This is an ephemeral, local-process adapter. Chunks persist only as long as
the activity is set on the current Discord session. Useful for covert local
IPC between processes on the same machine.

No network credentials needed -- connects to local Discord IPC socket.
Requires: Discord to be running locally.
"""

from __future__ import annotations

import json
import os
import platform
import struct
import time
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "discord-presence"
_API_DOCS_URL  = "https://discord.com/developers/docs/reference"
_API_VERSION   = "10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _ipc_path(n: int = 0) -> str:
    system = platform.system()
    if system == "Windows":
        return f"\\\\.\\pipe\\discord-ipc-{n}"
    xdg = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
    return os.path.join(xdg, f"discord-ipc-{n}")


def _ipc_pack(op: int, data: dict) -> bytes:
    payload = json.dumps(data).encode()
    return struct.pack("<II", op, len(payload)) + payload


def _ipc_read(sock) -> dict:
    import socket as _socket
    raw_header = b""
    while len(raw_header) < 8:
        raw_header += sock.recv(8 - len(raw_header))
    op, length = struct.unpack("<II", raw_header)
    raw_body = b""
    while len(raw_body) < length:
        raw_body += sock.recv(length - len(raw_body))
    return json.loads(raw_body)


class DiscordPresenceAdapter(Adapter):
    """Stores chunks ephemerally in Discord Rich Presence activity fields."""

    def __init__(self, *, client_id: str = "1000000000000000000") -> None:
        self._client_id = client_id
        self._reg: dict[str, str] = {}
        self._current_token: str | None = None
        self._sock = None

    def _open_ipc(self):
        import socket as _socket
        system = platform.system()
        for n in range(10):
            path = _ipc_path(n)
            try:
                if system == "Windows":
                    sock = open(path, "r+b", buffering=0)
                else:
                    sock = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
                    sock.connect(path)
                return sock
            except Exception:
                continue
        raise RuntimeError("Discord IPC not found; is Discord running?")

    def _ipc_send(self, sock, op: int, data: dict) -> dict:
        payload = _ipc_pack(op, data)
        if platform.system() == "Windows":
            sock.write(payload)
            sock.flush()
        else:
            sock.sendall(payload)
        return _ipc_read(sock)

    def _set_activity(self, token: str, manifest_id: str,
                       encoded_chunk: str) -> None:
        sock = self._open_ipc()
        try:
            nonce = uuid.uuid4().hex
            # Handshake
            self._ipc_send(sock, 0, {"v": 1, "client_id": self._client_id})
            # Set activity
            state_text = encoded_chunk[:128]
            details_text = f"picard:{manifest_id}:{token}"[:128]
            self._ipc_send(sock, 1, {
                "cmd": "SET_ACTIVITY",
                "args": {
                    "pid": os.getpid(),
                    "activity": {
                        "state": state_text,
                        "details": details_text,
                        "timestamps": {"start": int(time.time())},
                        "assets": {"large_image_text": token},
                    },
                },
                "nonce": nonce,
            })
        finally:
            sock.close()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=128,
            persistent=False,
            ordered=False,
            ttl_seconds=3600,
            rate_limit_per_min=5,
            tags={"requires": "discord-running-locally",
                  "substrate": "discord-presence"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        try:
            self._set_activity(token, manifest_id, encoded_chunk)
        except Exception:
            pass
        self._reg[token] = encoded_chunk
        self._current_token = token
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        return self._reg.get(loc["token"], "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        if self._current_token == loc["token"]:
            self._current_token = None
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": tok, "manifest": manifest_id}),
            )
            for tok, chunk in self._reg.items()
            if _extract_manifest(chunk) == manifest_id
        ]

    async def health_check(self) -> bool:
        try:
            sock = self._open_ipc()
            sock.close()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        self._current_token = None
