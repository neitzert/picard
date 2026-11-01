"""DNS NAPTR record adapter -- stores chunks in DNS NAPTR regexp fields.

Encodes chunks in NAPTR record regexp fields via Route53.  The regexp field
in a NAPTR record can carry arbitrary data up to ~255 bytes.

Requires: pip install boto3 dnspython
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dns-naptr"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc3403"
_API_VERSION   = "rfc3403"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "hmac"


class DNSNAPTRAdapter(Adapter):
    """Scatter chunks in DNS NAPTR record regexp fields via Route53."""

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
            tags={"requires": "boto3,dnspython", "substrate": "dns-naptr-regexp"},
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
        b64 = base64.urlsafe_b64encode(payload).decode()
        chunk_id = hashlib.sha256(payload).hexdigest()[:16]
        record_name = f"_picard-{chunk_id}.{self._zone_name}."
        # NAPTR: order flags service regexp replacement
        value = f'10 10 "U" "E2U+picard" "{b64}." .'

        def _create():
            client = self._client()
            zone_id = self._get_zone_id(client)
            client.change_resource_record_sets(
                HostedZoneId=zone_id,
                ChangeBatch={"Changes": [{"Action": "CREATE", "ResourceRecordSet": {
                    "Name": record_name, "Type": "NAPTR", "TTL": self._ttl,
                    "ResourceRecords": [{"Value": value}],
                }}]},
            )

        await asyncio.to_thread(_create)
        location = f"dns-naptr://{record_name}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        record_name = ref.location.removeprefix("dns-naptr://")

        def _query():
            try:
                import dns.resolver
            except ImportError:
                raise ImportError("dnspython required: pip install dnspython")
            answers = dns.resolver.resolve(record_name, "NAPTR")
            for rr in answers:
                parts = str(rr).split('"')
                for part in parts:
                    try:
                        decoded = base64.urlsafe_b64decode(part.rstrip(".") + "==").decode("utf-8")
                        if decoded.startswith("PCHK:"):
                            return decoded
                    except Exception:
                        continue
            raise KeyError(f"NAPTR record not found: {record_name}")

        return await asyncio.to_thread(_query)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
        record_name = ref.location.removeprefix("dns-naptr://")
        encoded_chunk = self._registry[ref.location]
        payload = encoded_chunk.encode("utf-8")
        b64 = base64.urlsafe_b64encode(payload).decode()
        value = f'10 10 "U" "E2U+picard" "{b64}." .'

        def _delete():
            client = self._client()
            zone_id = self._get_zone_id(client)
            client.change_resource_record_sets(
                HostedZoneId=zone_id,
                ChangeBatch={"Changes": [{"Action": "DELETE", "ResourceRecordSet": {
                    "Name": record_name, "Type": "NAPTR", "TTL": self._ttl,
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
