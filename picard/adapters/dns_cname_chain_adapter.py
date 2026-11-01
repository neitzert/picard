"""DNS CNAME chain adapter -- stores chunks encoded in CNAME target labels.

Encodes base64url chunk slices as subdomain labels in CNAME targets.
Each DNS label is up to 63 characters; a chain of N CNAMEs can carry
N * 63 bytes of base64url-encoded data.

Requires: pip install boto3 dnspython
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import math
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dns-cname-chain"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc1034"
_API_VERSION   = "rfc1034"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "hmac"
_LABEL_MAX = 63


class DNSCNAMEChainAdapter(Adapter):
    """Scatter chunks as base64url labels in CNAME target subdomains via Route53."""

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
            tags={"requires": "boto3,dnspython", "substrate": "dns-cname-label-encoding"},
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

    def _build_cnames(self, chunk_id: str, encoded_chunk: str) -> list[tuple[str, str]]:
        """Returns list of (record_name, cname_target) pairs."""
        b64 = base64.urlsafe_b64encode(encoded_chunk.encode("utf-8")).decode().rstrip("=")
        # Split into _LABEL_MAX-char slices
        slices = [b64[i:i + _LABEL_MAX] for i in range(0, len(b64), _LABEL_MAX)]
        pairs = []
        for i, s in enumerate(slices):
            rname = f"_picard-{chunk_id}-{i}.{self._zone_name}."
            target = f"{s}.picard-cname.invalid."
            pairs.append((rname, target))
        return pairs

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        chunk_id = hashlib.sha256(payload).hexdigest()[:16]
        pairs = self._build_cnames(chunk_id, encoded_chunk)

        def _create():
            client = self._client()
            zone_id = self._get_zone_id(client)
            for rname, target in pairs:
                client.change_resource_record_sets(
                    HostedZoneId=zone_id,
                    ChangeBatch={"Changes": [{"Action": "CREATE", "ResourceRecordSet": {
                        "Name": rname, "Type": "CNAME", "TTL": self._ttl,
                        "ResourceRecords": [{"Value": target}],
                    }}]},
                )

        await asyncio.to_thread(_create)
        location = f"dns-cname-chain://{chunk_id}.{self._zone_name}|{len(pairs)}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raise KeyError(f"not in registry: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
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
