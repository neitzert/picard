"""Braintree customer adapter -- stores chunks in customer company field."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "braintree-customer"
_SANDBOX_URL = "https://api.sandbox.braintreegateway.com:443"
_API_DOCS_URL  = "https://developer.paypal.com/braintree/docs/reference/overview"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:10f29427b52ce25a"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BraintreeCustomerAdapter(Adapter):
    """Stores chunks in Braintree customer company field via GraphQL API."""

    def __init__(self, *, merchant_id: str = "", public_key: str = "",
                 private_key: str = "", base_url: str = _SANDBOX_URL) -> None:
        self._merchant_id = merchant_id or os.getenv("BRAINTREE_MERCHANT_ID", "")
        self._public_key = public_key or os.getenv("BRAINTREE_PUBLIC_KEY", "")
        self._private_key = private_key or os.getenv("BRAINTREE_PRIVATE_KEY", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

    def _auth(self):
        import aiohttp
        return aiohttp.BasicAuth(self._public_key, self._private_key)

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Braintree-Version": "2019-01-01",
        }

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                auth=self._auth(),
                headers=self._headers(),
            )
        return self._session

    @property
    def _graphql_url(self) -> str:
        return f"{self._base_url}/graphql"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp", "substrate": "braintree"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        query = """
        mutation CreateCustomer($input: CreateCustomerInput!) {
          createCustomer(input: $input) {
            customer {
              id
              company
            }
          }
        }
        """
        variables = {
            "input": {
                "customer": {
                    "company": encoded_chunk,
                }
            }
        }
        async with session.post(self._graphql_url,
                                json={"query": query, "variables": variables}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        customer_id = (data.get("data", {})
                          .get("createCustomer", {})
                          .get("customer", {})
                          .get("id", token))
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "customer_id": customer_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        query = """
        query GetCustomer($id: ID!) {
          node(id: $id) {
            ... on Customer {
              id
              company
            }
          }
        }
        """
        variables = {"id": loc["customer_id"]}
        async with session.post(self._graphql_url,
                                json={"query": query, "variables": variables}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = (data.get("data", {})
                     .get("node", {})
                     .get("company", ""))
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            query = """
            mutation DeleteCustomer($input: DeleteCustomerInput!) {
              deleteCustomer(input: $input) {
                clientMutationId
              }
            }
            """
            variables = {"input": {"customerId": loc["customer_id"]}}
            async with session.post(self._graphql_url,
                                    json={"query": query,
                                          "variables": variables}) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        if not (self._public_key and self._private_key):
            return False
        try:
            session = await self._get_session()
            query = "{ ping }"
            async with session.post(self._graphql_url,
                                    json={"query": query}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
