"""AWS SSM Parameter Store adapter -- stores chunks as String parameters."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "aws-ssm-param"
_API_DOCS_URL  = "https://docs.aws.amazon.com/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:98e61f2e73e5c621"
_AUTH_TYPE     = "hmac"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AwsSsmParamAdapter(Adapter):

    def __init__(self, *, region: str = "us-east-1",
                 access_key_id: str = "", secret_access_key: str = "",
                 prefix: str = "/picard") -> None:
        self._region = region
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self._prefix = prefix
        self._client = None

    def _get_client(self):
        if self._client is None:
            import boto3
            kwargs: dict = {"region_name": self._region}
            if self._access_key_id:
                kwargs["aws_access_key_id"] = self._access_key_id
                kwargs["aws_secret_access_key"] = self._secret_access_key
            self._client = boto3.client("ssm", **kwargs)
        return self._client

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=40,
            tags={"substrate": "aws-ssm", "requires": "boto3"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        name = f"{self._prefix}/{manifest_id}/{token}"

        def _put():
            self._get_client().put_parameter(
                Name=name,
                Value=encoded_chunk,
                Type="String",
                Overwrite=True,
            )

        await asyncio.to_thread(_put)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"name": name, "token": token,
                                 "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)

        def _get():
            resp = self._get_client().get_parameter(Name=loc["name"])
            return resp["Parameter"]["Value"]

        return await asyncio.to_thread(_get)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)

        def _del():
            try:
                self._get_client().delete_parameter(Name=loc["name"])
                return True
            except Exception:
                return False

        return await asyncio.to_thread(_del)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            path = f"{self._prefix}/{manifest_id}/"
            paginator = self._get_client().get_paginator("get_parameters_by_path")
            refs = []
            for page in paginator.paginate(Path=path):
                for param in page.get("Parameters", []):
                    name = param["Name"]
                    token = name.rsplit("/", 1)[-1]
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"name": name, "token": token,
                                             "manifest_id": manifest_id}),
                    ))
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        import asyncio
        try:
            def _check():
                self._get_client().describe_parameters(MaxResults=1)
            await asyncio.to_thread(_check)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._client = None
