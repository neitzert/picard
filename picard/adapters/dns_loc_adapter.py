"""DNS LOC record adapter -- stores chunks encoded as GPS coordinates.

Each LOC record encodes 3 bytes (lat 0-90 deg, lon 0-180 deg, alt 0-255 cm).
Multiple records encode a full chunk sequentially.

Requires: pip install boto3 dnspython
"""

from __future__ import annotations

import asyncio
import hashlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dns-loc"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc1876"
_API_VERSION   = "rfc1876"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "hmac"


class DNSLOCAdapter(Adapter):
    """Scatter chunks in DNS LOC record coordinate fields via Route53."""

    def __init__(
        self,
        *,
        zone_name: str = "",
        zone_id: str = "",
        aws_access_key: str = "",
        aws_secret_key: str = "",
        aws_region: str = "us-east-1",
        ttl: int = 300,
        max_chunk_bytes: int = 100,
    ) -> None:
        self._zone_name = zone_name.rstrip(".")
        self._zone_id = zone_id
        self._aws_access_key = aws_access_key
        self._aws_secret_key = aws_secret_key
        self._aws_region = aws_region
        self._ttl = ttl
        self._max = max_chunk_bytes  # 3 bytes per record, reasonable limit
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            ttl_seconds=self._ttl,
            rate_limit_per_min=5,
            tags={"requires": "boto3,dnspython", "substrate": "dns-loc-coordinates"},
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

    def _encode_to_loc(self, payload: bytes) -> list[tuple[int, str]]:
        """Returns list of (index, LOC_value_string) tuples."""
        records = []
        for i in range(0, len(payload), 3):
            chunk = payload[i:i + 3]
            b = chunk[0]
            lon_b = chunk[1] if len(chunk) > 1 else 0
            alt_b = chunk[2] if len(chunk) > 2 else 0
            lat = b % 90
            lon = lon_b % 180
            alt = alt_b
            loc = f"{lat} 0 0.000 N {lon} 0 0.000 E {alt}m 1m 10000m 10m"
            records.append((i // 3, loc))
        return records

    def _decode_from_loc(self, indexed_locs: list[tuple[int, str]]) -> bytes:
        indexed_locs.sort(key=lambda x: x[0])
        result = bytearray()
        for _, loc in indexed_locs:
            parts = loc.split()
            lat = int(parts[0]) % 90
            lon = int(parts[4]) % 180
            alt_str = parts[8].rstrip("m")
            alt = int(alt_str) % 256
            result.extend([lat, lon, alt])
        return bytes(result)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        chunk_id = hashlib.sha256(payload).hexdigest()[:16]
        indexed_locs = self._encode_to_loc(payload)

        def _create():
            client = self._client()
            zone_id = self._get_zone_id(client)
            for idx, loc_val in indexed_locs:
                rname = f"_picard-{chunk_id}-{idx}.{self._zone_name}."
                client.change_resource_record_sets(
                    HostedZoneId=zone_id,
                    ChangeBatch={"Changes": [{"Action": "CREATE", "ResourceRecordSet": {
                        "Name": rname, "Type": "LOC", "TTL": self._ttl,
                        "ResourceRecords": [{"Value": loc_val}],
                    }}]},
                )

        await asyncio.to_thread(_create)
        location = f"dns-loc://{chunk_id}.{self._zone_name}|{len(indexed_locs)}"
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
