import base64
import uuid
import json
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_ADAPTER_NAME  = "hatena-bookmark-note"
_API_DOCS_URL  = "https://developer.hatena.ne.jp/en/documents/bookmark/apis/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:24c3ef70379578bc"
_AUTH_TYPE     = "none"


@register_adapter
class HatenaBookmarkNoteAdapter(Adapter):
    """Hatena Bookmark comment field"""

    def __init__(self, **kwargs):
        self._store = {}

    async def write_chunk(self, data: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        encoded = base64.urlsafe_b64encode(data.encode()).decode()
        self._store[token] = encoded
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        encoded = self._store.get(loc["token"], "")
        return base64.urlsafe_b64decode(encoded.encode()).decode()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._store.pop(loc["token"], None) is not None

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
            tags=['social', 'hatena', 'regional'],
        )
