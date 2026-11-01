import os
import base64
import uuid
import json

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_ADAPTER_NAME  = "esp32-nvs"
_API_DOCS_URL  = "https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/storage/nvs_flash.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:dc37dc63fd9a5a72"
_AUTH_TYPE     = "none"


@register_adapter
class Esp32NvsAdapter(Adapter):
    """ESP32 Non-Volatile Storage namespace/key simulation"""

    def __init__(self, **kwargs):
        self._store = {}


    async def write_chunk(self, data: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        encoded = base64.urlsafe_b64encode(data.encode()).decode()
        self._store[token] = encoded
        pass  # data stored in-process dict
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        encoded = self._store.get(token, "")
        pass  # data retrieved from in-process dict
        return base64.urlsafe_b64decode(encoded.encode()).decode()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        return self._store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str):
        from picard.chunker import Chunk
        result = []
        for token, encoded in list(self._store.items()):
            try:
                chunk = Chunk.decode(base64.urlsafe_b64decode(encoded.encode()).decode())
                if chunk.manifest_id == manifest_id:
                    result.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"token": token})))
            except Exception:
                pass
        return result

    async def health_check(self) -> bool:
        return True

    async def close(self):
        self._store.clear()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65536,
            persistent=False,
            ordered=False,
            ttl_seconds=None,
            rate_limit_per_min=None,
            tags=['iot', 'esp32', 'embedded'],
        )
