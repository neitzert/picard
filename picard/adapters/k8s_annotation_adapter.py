"""Kubernetes annotation adapter -- stores chunks as annotations on arbitrary k8s resources.

Annotations are metadata key/value strings attached to any k8s object.
Uses the Kubernetes REST API (PATCH with strategic merge or JSON merge patch).

Requires: aiohttp
Env: KUBECONFIG or KUBERNETES_SERVICE_HOST (in-cluster)
"""
from __future__ import annotations

import base64
import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "k8s-annotation"
_API_DOCS_URL  = "https://kubernetes.io/docs/reference/kubernetes-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_ANNO_PREFIX = "picard.io/"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


def _load_kubeconfig() -> tuple[str, str]:
    """Return (server_url, bearer_token) from kubeconfig or in-cluster SA."""
    sa_token = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")
    sa_host = os.environ.get("KUBERNETES_SERVICE_HOST", "")
    if sa_host and sa_token.exists():
        port = os.environ.get("KUBERNETES_SERVICE_PORT_HTTPS", "443")
        return f"https://{sa_host}:{port}", sa_token.read_text().strip()

    kc_path = os.environ.get("KUBECONFIG", str(Path.home() / ".kube" / "config"))
    if not Path(kc_path).exists():
        return "", ""
    import yaml
    with open(kc_path) as f:
        kc = yaml.safe_load(f)
    ctx_name = kc.get("current-context", "")
    ctx = next((c["context"] for c in kc.get("contexts", []) if c["name"] == ctx_name), {})
    cluster_name = ctx.get("cluster", "")
    user_name = ctx.get("user", "")
    cluster = next(
        (c["cluster"] for c in kc.get("clusters", []) if c["name"] == cluster_name), {}
    )
    user = next((u["user"] for u in kc.get("users", []) if u["name"] == user_name), {})
    server = cluster.get("server", "")
    token = user.get("token", "")
    return server, token


class K8sAnnotationAdapter(Adapter):
    """Scatter chunks as Kubernetes object annotations."""

    def __init__(
        self,
        server: str = "",
        token: str = "",
        namespace: str = "default",
        resource_kind: str = "ConfigMap",
        resource_name: str = "picard-store",
    ) -> None:
        if not server:
            server, token = _load_kubeconfig()
        self._server = server.rstrip("/")
        self._token = token
        self._ns = namespace
        self._kind = resource_kind.lower() + "s"
        self._resource = resource_name
        self._session = None

    def _headers(self) -> dict:
        h = {"Content-Type": "application/merge-patch+json", "Accept": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    async def _sess(self):
        if self._session is None:
            import aiohttp
            import ssl
            ssl_ctx = ssl.create_default_context()
            ca = Path("/var/run/secrets/kubernetes.io/serviceaccount/ca.crt")
            if ca.exists():
                ssl_ctx.load_verify_locations(str(ca))
            else:
                ssl_ctx.check_hostname = False
                ssl_ctx.verify_mode = ssl.CERT_NONE
            conn = aiohttp.TCPConnector(ssl=ssl_ctx)
            self._session = aiohttp.ClientSession(headers=self._headers(), connector=conn)
        return self._session

    def _resource_url(self) -> str:
        return (
            f"{self._server}/api/v1/namespaces/{self._ns}"
            f"/{self._kind}/{self._resource}"
        )

    async def _ensure_resource(self) -> None:
        sess = await self._sess()
        async with sess.get(self._resource_url()) as resp:
            if resp.status == 200:
                return
        create_url = f"{self._server}/api/v1/namespaces/{self._ns}/{self._kind}"
        body = {
            "apiVersion": "v1",
            "kind": self._kind.rstrip("s").capitalize(),
            "metadata": {"name": self._resource, "namespace": self._ns},
        }
        async with sess.post(
            create_url,
            data=json.dumps(body),
            headers={"Content-Type": "application/json"},
        ) as resp:
            if resp.status not in (200, 201, 409):
                resp.raise_for_status()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=240_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"requires": "aiohttp,pyyaml", "substrate": "k8s-annotation"},
        )

    def _anno_key(self, mid: str, token: str) -> str:
        return f"{_ANNO_PREFIX}{mid[:8]}.{token}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:8]
        await self._ensure_resource()
        key = self._anno_key(mid, token)
        patch = {"metadata": {"annotations": {key: encoded_chunk}}}
        sess = await self._sess()
        async with sess.patch(self._resource_url(), data=json.dumps(patch)) as resp:
            resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._resource_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        annos = data.get("metadata", {}).get("annotations", {})
        if loc["key"] not in annos:
            raise KeyError(f"Annotation {loc['key']} not found")
        return annos[loc["key"]]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        patch = {"metadata": {"annotations": {loc["key"]: None}}}
        sess = await self._sess()
        async with sess.patch(self._resource_url(), data=json.dumps(patch)) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"{_ANNO_PREFIX}{manifest_id[:8]}."
        sess = await self._sess()
        async with sess.get(self._resource_url()) as resp:
            if resp.status == 404:
                return []
            resp.raise_for_status()
            data = await resp.json()
        annos = data.get("metadata", {}).get("annotations", {})
        refs = []
        for key in annos:
            if key.startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"key": key, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._server:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._server}/readyz") as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
