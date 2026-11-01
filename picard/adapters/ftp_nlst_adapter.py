"""FTP NLST adapter -- in-process FTP server.

Encodes chunks as virtual filenames in an FTP directory listing.
Requires pyftpdlib.
"""

from __future__ import annotations

import json
import threading
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "ftp-nlst"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc959"
_API_VERSION   = "rfc-959"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class FtpNlstAdapter(Adapter):
    """In-process FTP server storing chunks as retrievable virtual files."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self._host = host
        self._port = port
        self._store: dict[str, str] = {}
        self._server_thread: threading.Thread | None = None
        self._actual_port: int = port
        self._ftpd: object | None = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65_536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "ftp-nlst", "layer": "application"},
        )

    def _ensure_server(self) -> int:
        if self._ftpd is not None:
            return self._actual_port
        try:
            from pyftpdlib.handlers import FTPHandler  # type: ignore[import]
            from pyftpdlib.filesystems import AbstractedFS  # type: ignore[import]
            from pyftpdlib.authorizers import DummyAuthorizer  # type: ignore[import]
            from pyftpdlib.servers import FTPServer  # type: ignore[import]
            import io
        except ImportError:
            raise ImportError("pyftpdlib is required for ftp-nlst adapter")

        store = self._store

        class _PicardFS(AbstractedFS):
            def listdir(self, path: str):  # type: ignore[override]
                return list(store.keys())

            def open(self, filename: str, mode: str):  # type: ignore[override]
                chunk = store.get(filename, "")
                return io.BytesIO(chunk.encode())

            def isfile(self, path: str) -> bool:
                return path.lstrip("/") in store

            def isdir(self, path: str) -> bool:
                return path == "/"

            def getsize(self, path: str) -> int:
                return len(store.get(path.lstrip("/"), ""))

            def getmtime(self, path: str) -> float:
                return 0.0

            def realpath(self, path: str) -> str:
                return path

            def validpath(self, path: str) -> bool:
                return True

        auth = DummyAuthorizer()
        auth.add_anonymous("/", perm="elr")

        handler = FTPHandler
        handler.authorizer = auth
        handler.abstracted_fs = _PicardFS
        handler.passive_ports = range(60000, 60100)

        self._ftpd = FTPServer((self._host, self._port), handler)
        self._actual_port = self._ftpd.socket.getsockname()[1]
        t = threading.Thread(target=self._ftpd.serve_forever, kwargs={"timeout": 0.1}, daemon=True)
        t.start()
        self._server_thread = t
        return self._actual_port

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        self._store[token] = encoded_chunk
        port = await asyncio.to_thread(self._ensure_server)
        return StoredChunkRef(
            adapter_name=_ADAPTER_NAME,
            location=json.dumps({"token": token, "port": port}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token not in self._store:
            raise KeyError(f"chunk {token!r} not found")
        return self._store[token]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return self._store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio
        port = await asyncio.to_thread(self._ensure_server)
        refs = []
        for token, encoded in list(self._store.items()):
            try:
                if Chunk.decode(encoded).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_ADAPTER_NAME,
                        location=json.dumps({"token": token, "port": port}),
                    ))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        try:
            import asyncio
            await asyncio.to_thread(self._ensure_server)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._ftpd is not None:
            try:
                self._ftpd.close_all()  # type: ignore[attr-defined]
            except Exception:
                pass
            self._ftpd = None
