"""DigitalOcean Spaces adapter -- S3-compatible object storage."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "do-spaces"
_API_DOCS_URL  = "https://docs.digitalocean.com/reference/api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:548dd2d8a39eb9b3"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DigitalOceanSpacesAdapter(Adapter):

    def __init__(self, *, region: str = "nyc3",
                 access_key: str = "", secret_key: str = "",
                 bucket: str = "picard-chunks") -> None:
        self._region = region
        self._access_key = access_key
        self._secret_key = secret_key
        self._bucket = bucket
        self._client = None
        self._reg: dict[str, str] = {}

    def _get_client(self):
        if self._client is None:
            import boto3
            self._client = boto3.client(
                "s3",
                region_name=self._region,
                endpoint_url=f"https://{self._region}.digitaloceanspaces.com",
                aws_access_key_id=self._access_key,
                aws_secret_access_key=self._secret_key,
            )
        return self._client

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=5_000_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=3000,
            tags={"substrate": "do-spaces", "requires": "boto3"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        key = f"picard/{manifest_id}/{token}"
        self._reg[token] = encoded_chunk

        def _put():
            self._get_client().put_object(
                Bucket=self._bucket,
                Key=key,
                Body=encoded_chunk.encode(),
                Metadata={"manifest-id": manifest_id},
            )

        if self._access_key:
            await asyncio.to_thread(_put)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "token": token,
                                 "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]

        def _get():
            resp = self._get_client().get_object(
                Bucket=self._bucket, Key=loc["key"])
            return resp["Body"].read().decode()

        return await asyncio.to_thread(_get)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)

        def _del():
            self._get_client().delete_object(
                Bucket=self._bucket, Key=loc["key"])
            return True

        if self._access_key:
            return await asyncio.to_thread(_del)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            prefix = f"picard/{manifest_id}/"
            resp = self._get_client().list_objects_v2(
                Bucket=self._bucket, Prefix=prefix)
            refs = []
            for obj in resp.get("Contents", []):
                key = obj["Key"]
                token = key.rsplit("/", 1)[-1]
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"key": key, "token": token,
                                         "manifest_id": manifest_id}),
                ))
            return refs

        if self._access_key:
            return await asyncio.to_thread(_list)
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"key": f"picard/{manifest_id}/{t}",
                                     "token": t, "manifest_id": manifest_id}),
            )
            for t, c in self._reg.items()
            if _manifest_from_chunk(c) == manifest_id
        ]

    async def health_check(self) -> bool:
        if not self._access_key:
            return True
        try:
            import asyncio
            def _check():
                self._get_client().head_bucket(Bucket=self._bucket)
            await asyncio.to_thread(_check)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._client = None
