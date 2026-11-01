"""Wasabi S3-compatible storage adapter -- stores chunks in Wasabi buckets."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "wasabi-s3"
_API_DOCS_URL  = "https://docs.wasabi.com/docs/wasabi-api-guide"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_ENDPOINTS = {
    "us-east-1": "https://s3.wasabisys.com",
    "us-east-2": "https://s3.us-east-2.wasabisys.com",
    "us-west-1": "https://s3.us-west-1.wasabisys.com",
    "eu-central-1": "https://s3.eu-central-1.wasabisys.com",
    "ap-northeast-1": "https://s3.ap-northeast-1.wasabisys.com",
}


class WasabiS3Adapter(Adapter):
    """Scatter chunks into Wasabi S3-compatible object storage."""

    def __init__(
        self,
        access_key_id: str = "",
        secret_access_key: str = "",
        bucket: str = "",
        *,
        region: str = "us-east-1",
        max_chunk_bytes: int = 5368709120,
    ) -> None:
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self._bucket = bucket
        self._region = region
        self._endpoint = _ENDPOINTS.get(region, "https://s3.wasabisys.com")
        self._max = max_chunk_bytes
        self._client = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "cloud-storage", "platform": "wasabi"},
        )

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import boto3
        except ImportError:
            raise ImportError("wasabi-s3 adapter requires boto3: pip install boto3")
        self._client = boto3.client(
            "s3",
            endpoint_url=self._endpoint,
            aws_access_key_id=self._access_key_id,
            aws_secret_access_key=self._secret_access_key,
            region_name=self._region,
        )
        return self._client

    def _key(self, chunk_id: str) -> str:
        return f"picard/{chunk_id[:2]}/{chunk_id}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        client = self._get_client()
        chunk_id = uuid.uuid4().hex
        key = self._key(chunk_id)
        client.put_object(Bucket=self._bucket, Key=key, Body=encoded_chunk.encode("utf-8"))
        loc = json.dumps({"key": key, "bucket": self._bucket})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        client = self._get_client()
        loc = json.loads(ref.location)
        resp = client.get_object(Bucket=loc["bucket"], Key=loc["key"])
        return resp["Body"].read().decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            client = self._get_client()
            loc = json.loads(ref.location)
            client.delete_object(Bucket=loc["bucket"], Key=loc["key"])
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        client = self._get_client()
        refs: list[StoredChunkRef] = []
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self._bucket, Prefix="picard/"):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                try:
                    resp = client.get_object(Bucket=self._bucket, Key=key)
                    content = resp["Body"].read().decode("utf-8", errors="replace")
                    if manifest_id in content:
                        refs.append(StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=json.dumps({"key": key, "bucket": self._bucket}),
                        ))
                except Exception:
                    pass
        return refs

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            client.head_bucket(Bucket=self._bucket)
            return True
        except Exception:
            return False
