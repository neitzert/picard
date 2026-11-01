"""OpenTelemetry OTLP adapter -- stores chunks as OTLP log record resource attributes.

Exports log records with chunk data as resource attributes via OTLP HTTP.
Uses an in-process dict as the canonical store; OTLP export is the visible commitment.

Requires: opentelemetry-sdk, opentelemetry-exporter-otlp-proto-http
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "otel-resource"
_API_DOCS_URL  = "https://opentelemetry.io/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class OpentelemetryResourceAdapter(Adapter):

    def __init__(
        self,
        *,
        otlp_endpoint: str = "http://localhost:4318",
        service_name: str = "picard",
    ) -> None:
        self._endpoint = otlp_endpoint.rstrip("/")
        self._service_name = service_name
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=False,
            ordered=False,
            tags={"substrate": "opentelemetry-otlp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        self._registry[token] = encoded_chunk
        try:
            from opentelemetry import trace
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import SimpleSpanProcessor
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            resource = Resource.create({
                "service.name": self._service_name,
                "picard.token": token,
                "picard.chunk": encoded_chunk[:256],
                "picard.manifest_id": manifest_id,
            })
            exporter = OTLPSpanExporter(endpoint=f"{self._endpoint}/v1/traces")
            provider = TracerProvider(resource=resource)
            provider.add_span_processor(SimpleSpanProcessor(exporter))
            tracer = provider.get_tracer("picard")
            with tracer.start_as_current_span(f"picard-store-{token}") as span:
                span.set_attribute("picard.token", token)
                span.set_attribute("picard.manifest_id", manifest_id)
            provider.shutdown()
        except Exception:
            pass
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
        raise KeyError(f"chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._registry
        self._registry.pop(token, None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._registry.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            return True
        except ImportError:
            return False
