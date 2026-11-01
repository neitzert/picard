"""DNS CAA record adapter -- stores chunks in DNS CAA record iodef fields.

Uses the Route53 API to create CAA records with the chunk encoded in the
iodef tag value.  The iodef tag can carry a URL or arbitrary data; we use
the data: URI scheme to embed the chunk.

Requires: pip install picard-store[aws]  (boto3)
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dns-caa-record"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc8659"
_API_VERSION   = "rfc8659"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "hmac"


class DNSCAAAdapter(Adapter):
    """Scatter chunks into DNS CAA record iodef fields via Route53."""

    def __init__(
        self,
        *,
        zone_name: str = "",
        zone_id: str = "",
        aws_access_key: str = "",
        aws_secret_key: str = "",
        aws_region: str = "us-east-1",
        provider: str = "route53",
        ttl: int = 300,
        max_chunk_bytes: int = 200,
    ) -> None:
        self._zone_name = zone_name.rstrip(".")
        self._zone_id = zone_id
        self._aws_access_key = aws_access_key
        self._aws_secret_key = aws_secret_key
        self._aws_region = aws_region
        self._provider = provider
        self._ttl = ttl
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            ttl_seconds=self._ttl,
            rate_limit_per_min=5,
            tags={
                "requires": "boto3",
                "substrate": "dns-caa-iodef",
                "provider": self._provider,
            },
        )

    def _client(self):
        try:
            import boto3
        except ImportError:
            raise ImportError("boto3 required: pip install boto3")
        kwargs = {"region_name": self._aws_region}
        if self._aws_access_key:
            kwargs["aws_access_key_id"] = self._aws_access_key
            kwargs["aws_secret_access_key"] = self._aws_secret_key
        return boto3.client("route53", **kwargs)

    def _get_zone_id(self, client) -> str:
        if self._zone_id:
            return self._zone_id
        paginator = client.get_paginator("list_hosted_zones")
        for page in paginator.paginate():
            for zone in page["HostedZones"]:
                if zone["Name"].rstrip(".") == self._zone_name:
                    return zone["Id"].split("/")[-1]
        raise RuntimeError(f"hosted zone not found: {self._zone_name}")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        b64_chunk = base64.urlsafe_b64encode(chunk_bytes).decode()
        import hashlib
        chunk_id = hashlib.sha256(chunk_bytes).hexdigest()[:16]
        record_name = f"_picard-{chunk_id}.{self._zone_name}."
        iodef_value = f'"1 iodef "data:text/plain;base64,{b64_chunk}""'

        def _create():
            client = self._client()
            zone_id = self._get_zone_id(client)
            client.change_resource_record_sets(
                HostedZoneId=zone_id,
                ChangeBatch={
                    "Changes": [
                        {
                            "Action": "CREATE",
                            "ResourceRecordSet": {
                                "Name": record_name,
                                "Type": "CAA",
                                "TTL": self._ttl,
                                "ResourceRecords": [{"Value": iodef_value}],
                            },
                        }
                    ]
                },
            )
            return chunk_id

        await asyncio.to_thread(_create)
        location = f"dns-caa-record://{record_name}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        record_name = ref.location.removeprefix("dns-caa-record://")

        def _query():
            try:
                import dns.resolver
            except ImportError:
                raise ImportError("dnspython required: pip install dnspython")
            answers = dns.resolver.resolve(record_name, "CAA")
            for rr in answers:
                value = str(rr)
                if "iodef" in value and "data:text/plain;base64," in value:
                    b64_part = value.split("data:text/plain;base64,", 1)[1].rstrip('"')
                    return base64.urlsafe_b64decode(b64_part + "==").decode("utf-8")
            raise KeyError(f"iodef CAA record not found: {record_name}")

        chunk = await asyncio.to_thread(_query)
        self._registry[ref.location] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
        record_name = ref.location.removeprefix("dns-caa-record://")
        encoded_chunk = self._registry[ref.location]
        chunk_bytes = encoded_chunk.encode("utf-8")
        b64_chunk = base64.urlsafe_b64encode(chunk_bytes).decode()
        iodef_value = f'"1 iodef "data:text/plain;base64,{b64_chunk}""'

        def _delete():
            client = self._client()
            zone_id = self._get_zone_id(client)
            client.change_resource_record_sets(
                HostedZoneId=zone_id,
                ChangeBatch={
                    "Changes": [
                        {
                            "Action": "DELETE",
                            "ResourceRecordSet": {
                                "Name": record_name,
                                "Type": "CAA",
                                "TTL": self._ttl,
                                "ResourceRecords": [{"Value": iodef_value}],
                            },
                        }
                    ]
                },
            )

        await asyncio.to_thread(_delete)
        del self._registry[ref.location]
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        refs = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            def _check():
                client = self._client()
                client.list_hosted_zones(MaxItems="1")
                return True
            return await asyncio.to_thread(_check)
        except Exception:
            return False
