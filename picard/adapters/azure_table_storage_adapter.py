"""Azure Table Storage adapter -- stores chunks as table entities."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "azure-table-storage"
_TABLE = "picardchunks"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/rest/api/storageservices/table-service-rest-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:08d91603ce715c79"
_AUTH_TYPE     = "hmac"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AzureTableStorageAdapter(Adapter):

    def __init__(self, *, connection_string: str = "",
                 account_name: str = "", account_key: str = "",
                 table_name: str = _TABLE) -> None:
        self._connection_string = connection_string
        self._account_name = account_name
        self._account_key = account_key
        self._table_name = table_name
        self._client = None
        self._reg: dict[str, str] = {}

    def _get_client(self):
        if self._client is None:
            from azure.data.tables import TableServiceClient
            if self._connection_string:
                svc = TableServiceClient.from_connection_string(
                    self._connection_string)
            else:
                url = f"https://{self._account_name}.table.core.windows.net"
                from azure.core.credentials import AzureNamedKeyCredential
                cred = AzureNamedKeyCredential(self._account_name,
                                               self._account_key)
                svc = TableServiceClient(endpoint=url, credential=cred)
            self._client = svc.get_table_client(self._table_name)
            try:
                self._client.create_table()
            except Exception:
                pass
        return self._client

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "azure-table-storage",
                  "requires": "azure-data-tables"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk

        def _put():
            entity = {
                "PartitionKey": manifest_id,
                "RowKey": token,
                "Chunk": encoded_chunk,
            }
            self._get_client().upsert_entity(entity)

        if self._connection_string or self._account_name:
            await asyncio.to_thread(_put)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]

        def _get():
            entity = self._get_client().get_entity(
                partition_key=loc["manifest_id"], row_key=token)
            return entity["Chunk"]

        return await asyncio.to_thread(_get)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)

        def _del():
            try:
                self._get_client().delete_entity(
                    partition_key=loc["manifest_id"],
                    row_key=loc["token"])
                return True
            except Exception:
                return False

        if self._connection_string or self._account_name:
            return await asyncio.to_thread(_del)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            refs = []
            filt = f"PartitionKey eq '{manifest_id}'"
            for entity in self._get_client().query_entities(filt):
                token = entity["RowKey"]
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token,
                                         "manifest_id": manifest_id}),
                ))
            return refs

        if self._connection_string or self._account_name:
            return await asyncio.to_thread(_list)
        refs = []
        for token, chunk in self._reg.items():
            if _manifest_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token,
                                         "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        import asyncio
        try:
            def _check():
                self._get_client()
                return True
            return await asyncio.to_thread(_check)
        except Exception:
            return not self._connection_string and not self._account_name

    async def close(self) -> None:
        self._client = None
