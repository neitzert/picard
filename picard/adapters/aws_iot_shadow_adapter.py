"""AWS IoT Device Shadow adapter -- stores chunks in device shadow desired state.

Uses the AWS IoT REST API to write/read named shadow fields. Each chunk is stored
as a key in the desired state of a named shadow. Requires an IoT endpoint, thing
name, and boto3 credentials.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "aws-iot-shadow"
_API_DOCS_URL  = "https://docs.aws.amazon.com/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:98e61f2e73e5c621"
_AUTH_TYPE     = "hmac"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AwsIotShadowAdapter(Adapter):

    def __init__(
        self,
        *,
        endpoint: str = "",
        thing_name: str = "picard-store",
        shadow_name: str = "picard",
        region: str = "us-east-1",
        aws_access_key_id: str = "",
        aws_secret_access_key: str = "",
    ) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._thing = thing_name
        self._shadow = shadow_name
        self._region = region
        self._key_id = aws_access_key_id
        self._secret = aws_secret_access_key
        self._reg: dict[str, str] = {}

    def _client(self):
        import boto3
        kwargs: dict = {"region_name": self._region}
        if self._key_id:
            kwargs["aws_access_key_id"] = self._key_id
            kwargs["aws_secret_access_key"] = self._secret
        if self._endpoint:
            kwargs["endpoint_url"] = f"https://{self._endpoint}"
        return boto3.client("iot-data", **kwargs)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=30720,
            persistent=True,
            ordered=False,
            tags={"substrate": "aws-iot-shadow", "cloud": "aws"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._reg[token] = encoded_chunk

        def _put():
            client = self._client()
            payload = {
                "state": {
                    "desired": {
                        f"picard_{token}": encoded_chunk,
                        f"picard_manifest_{token}": manifest_id,
                    }
                }
            }
            client.update_thing_shadow(
                thingName=self._thing,
                shadowName=self._shadow,
                payload=json.dumps(payload).encode(),
            )

        await asyncio.to_thread(_put)
        loc = json.dumps({"token": token, "thing": self._thing, "shadow": self._shadow})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import asyncio

        def _get():
            client = self._client()
            resp = client.get_thing_shadow(
                thingName=loc["thing"],
                shadowName=loc.get("shadow", self._shadow),
            )
            body = json.loads(resp["payload"].read())
            return body["state"]["desired"][f"picard_{token}"]

        chunk = await asyncio.to_thread(_get)
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        self._reg.pop(token, None)

        def _del():
            client = self._client()
            payload = {
                "state": {
                    "desired": {
                        f"picard_{token}": None,
                        f"picard_manifest_{token}": None,
                    }
                }
            }
            client.update_thing_shadow(
                thingName=loc["thing"],
                shadowName=loc.get("shadow", self._shadow),
                payload=json.dumps(payload).encode(),
            )

        await asyncio.to_thread(_del)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                loc = json.dumps({"token": token, "thing": self._thing, "shadow": self._shadow})
                refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return refs

    async def health_check(self) -> bool:
        try:
            import asyncio
            await asyncio.to_thread(lambda: self._client())
            return True
        except Exception:
            return False
