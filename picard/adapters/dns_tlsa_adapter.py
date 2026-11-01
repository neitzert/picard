"""DNS TLSA record adapter -- stores chunks in DNS TLSA certificate association data.

DANE TLSA records (RFC 6698) carry certificate association data.  With usage=3,
selector=1, matching=0, the association data field is arbitrary bytes.

Requires: pip install boto3 dnspython
"""

from __future__ import annotations

import asyncio
import hashlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dns-tlsa"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc6698"
_API_VERSION   = "rfc6698"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "hmac"


class DNSTLSAAdapter(Adapter):
    """Scatter chunks in DNS TLSA record association data fields via Route53."""

    def __init__(
        self,
        *,
        zone_name: str = "",
        zone_id: str = "",
        aws_access_key: str = "",
        aws_secret_key: str = "",
        aws_region: str = "us-east-1",
        ttl: int = 300,
        max_chunk_bytes: int = 200,
    ) -> None:
        self._zone_name = zone_name.rstrip(".")
        self._zone_id = zone_id
        self._aws_access_key = aws_access_key
        self._aws_secret_key = aws_secret_key
        self._aws_region = aws_region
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
            tags={"requires": "boto3,dnspython", "substrate": "dns-tlsa-dane"},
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
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        hex_data = payload.hex()
        chunk_id = hashlib.sha256(payload).hexdigest()[:16]
        record_name = f"_picard-{chunk_id}.{self._zone_name}."
        # TLSA: usage selector matching-type certificate-assoc-data
        value = f"3 1 0 {hex_data}"

        def _create():
            client = self._client()
            zone_id = self._get_zone_id(client)
            client.change_resource_record_sets(
                HostedZoneId=zone_id,
                ChangeBatch={"Changes": [{"Action": "CREATE", "ResourceRecordSet": {
                    "Name": record_name, "Type": "TLSA", "TTL": self._ttl,
                    "ResourceRecords": [{"Value": value}],
                }}]},
            )

        await asyncio.to_thread(_create)
        location = f"dns-tlsa://{record_name}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        record_name = ref.location.removeprefix("dns-tlsa://")

        def _query():
            try:
                import dns.resolver
            except ImportError:
                raise ImportError("dnspython required")
            answers = dns.resolver.resolve(record_name, "TLSA")
            for rr in answers:
                parts = str(rr).split()
                if len(parts) >= 4 and parts[0] == "3" and parts[1] == "1" and parts[2] == "0":
                    return bytes.fromhex(parts[3]).decode("utf-8")
            raise KeyError(f"TLSA record not found: {record_name}")

        return await asyncio.to_thread(_query)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
        record_name = ref.location.removeprefix("dns-tlsa://")
        encoded_chunk = self._registry[ref.location]
        payload = encoded_chunk.encode("utf-8")
        hex_data = payload.hex()
        value = f"3 1 0 {hex_data}"

        def _delete():
            client = self._client()
            zone_id = self._get_zone_id(client)
            client.change_resource_record_sets(
                HostedZoneId=zone_id,
                ChangeBatch={"Changes": [{"Action": "DELETE", "ResourceRecordSet": {
                    "Name": record_name, "Type": "TLSA", "TTL": self._ttl,
                    "ResourceRecords": [{"Value": value}],
                }}]},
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
            import dns.resolver
            return True
        except ImportError:
            return False
