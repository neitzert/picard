"""JSON-RPC id-field adapter -- stores chunks in a self-hosted JSON-RPC server.

Starts a minimal aiohttp-based JSON-RPC 2.0 server.  Chunks are stored
in an in-process dict via the picard_store.set/get/delete/list methods.

Requires: pip install picard-store[jsonrpc]  (aiohttp)
"""

from __future__ import annotations

import asyncio
import json
import socket
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "jsonrpc-id-field"
_API_DOCS_URL  = "https://www.jsonrpc.org/specification"
_API_VERSION   = "2.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2564f1ee5cdb0c2c"
_AUTH_TYPE     = "none"


def _find_free_port() -> int:
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


class JSONRPCIdAdapter(Adapter):
    """Scatter chunks via a self-hosted JSON-RPC 2.0 server (aiohttp)."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 0,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._host = host
        self._port = port if port else _find_free_port()
        self._max = max_chunk_bytes
        self._store: dict[str, str] = {}
        self._runner = None
        self._started = False

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            tags={
                "requires": "aiohttp",
                "substrate": "jsonrpc-in-process",
                "port": str(self._port),
            },
        )

    async def _start_server(self) -> None:
        if self._started:
            return
        try:
            from aiohttp import web
        except ImportError:
            raise ImportError("aiohttp required: pip install aiohttp")

        store = self._store

        async def handle(request):
            try:
                body = await request.json()
            except Exception:
                return web.Response(
                    text=json.dumps({"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}, "id": None}),
                    content_type="application/json",
                )
            method = body.get("method", "")
            params = body.get("params", {})
            req_id = body.get("id")
            if isinstance(params, list):
                params = {}
            result = None
            error = None
            if method == "picard_store.set":
                store[params.get("key", "")] = params.get("value", "")
                result = True
            elif method == "picard_store.get":
                key = params.get("key", "")
                if key in store:
                    result = store[key]
                else:
                    error = {"code": -32001, "message": "not found"}
            elif method == "picard_store.delete":
                key = params.get("key", "")
                result = store.pop(key, None) is not None
            elif method == "picard_store.list":
                result = list(store.keys())
            elif method == "picard_store.ping":
                result = True
            else:
                error = {"code": -32601, "message": "Method not found"}
            resp = {"jsonrpc": "2.0", "id": req_id}
            if error:
                resp["error"] = error
            else:
                resp["result"] = result
            return web.Response(text=json.dumps(resp), content_type="application/json")

        app = web.Application()
        app.router.add_post("/jsonrpc", handle)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self._host, self._port)
        await site.start()
        self._started = True

    async def _rpc(self, method: str, params: dict) -> object:
        try:
            import httpx
        except ImportError:
            raise ImportError("httpx required")
        await self._start_server()
        req_id = str(uuid.uuid4())
        payload = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                f"http://{self._host}:{self._port}/jsonrpc",
                json=payload,
            )
            r.raise_for_status()
            result = r.json()
        if "error" in result:
            raise RuntimeError(result["error"])
        return result.get("result")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        import hashlib
        chunk_id = hashlib.sha256(payload).hexdigest()[:24]
        await self._rpc("picard_store.set", {"key": chunk_id, "value": encoded_chunk})
        location = f"jsonrpc-id-field://localhost:{self._port}/{chunk_id}"
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        chunk_id = ref.location.rsplit("/", 1)[-1]
        result = await self._rpc("picard_store.get", {"key": chunk_id})
        return str(result)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        chunk_id = ref.location.rsplit("/", 1)[-1]
        result = await self._rpc("picard_store.delete", {"key": chunk_id})
        return bool(result)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        all_keys = await self._rpc("picard_store.list", {})
        refs = []
        for key in all_keys or []:
            try:
                data = self._store.get(key, "")
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(
                        StoredChunkRef(
                            adapter_name=_NAME,
                            location=f"jsonrpc-id-field://localhost:{self._port}/{key}",
                        )
                    )
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            result = await self._rpc("picard_store.ping", {})
            return bool(result)
        except Exception:
            return False

    async def close(self) -> None:
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
            self._started = False
