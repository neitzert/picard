"""Atom feed / AtomPub adapter -- stores chunks in Atom feed entry content.

write_chunk publishes an Atom entry via the AtomPub protocol (RFC 5023).
read_chunk fetches the entry by its edit URL.
list_chunks searches the feed for entries tagged with manifest_id.

Requires: aiohttp, AtomPub service URL.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence
from xml.etree import ElementTree as ET  # nosemgrep: python.lang.security.use-defused-xml.use-defused-xml (ET imported to build elements only; untrusted XML is parsed with defusedxml)
from defusedxml import ElementTree as DET

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "atom-feed"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc4287"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_NS = "http://www.w3.org/2005/Atom"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AtomFeedAdapter(Adapter):

    def __init__(self, *, service_url: str = "") -> None:
        self._service_url = service_url.rstrip("/")
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            headers = {"Content-Type": "application/atom+xml"}
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,atompub-service-url", "substrate": "atom-feed-entry"},
        )

    def _build_entry(self, token: str, encoded_chunk: str, manifest_id: str) -> str:
        root = ET.Element(f"{{{_NS}}}entry")
        ET.SubElement(root, f"{{{_NS}}}title").text = f"picard-{token}"
        ET.SubElement(root, f"{{{_NS}}}summary").text = manifest_id
        content = ET.SubElement(root, f"{{{_NS}}}content")
        content.set("type", "text")
        content.text = encoded_chunk
        return ET.tostring(root, encoding="unicode", xml_declaration=False)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        body = self._build_entry(token, encoded_chunk, manifest_id)
        async with session.post(self._service_url, data=body) as resp:
            resp.raise_for_status()
            edit_url = resp.headers.get("Location", "")
            if not edit_url:
                data = await resp.text()
                root = DET.fromstring(data)
                for link in root.findall(f"{{{_NS}}}link"):
                    if link.get("rel") == "edit":
                        edit_url = link.get("href", "")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"edit_url": edit_url, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.get(loc["edit_url"]) as resp:
            resp.raise_for_status()
            data = await resp.text()
        root = DET.fromstring(data)
        content_el = root.find(f"{{{_NS}}}content")
        if content_el is not None:
            return content_el.text or ""
        raise KeyError("entry has no content element")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.delete(loc["edit_url"]) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        async with session.get(self._service_url) as resp:
            if resp.status != 200:
                return []
            data = await resp.text()
        root = DET.fromstring(data)
        refs = []
        for entry in root.findall(f"{{{_NS}}}entry"):
            summary_el = entry.find(f"{{{_NS}}}summary")
            if summary_el is not None and summary_el.text == manifest_id:
                title_el = entry.find(f"{{{_NS}}}title")
                token = (title_el.text or "").removeprefix("picard-")
                edit_url = ""
                for link in entry.findall(f"{{{_NS}}}link"):
                    if link.get("rel") == "edit":
                        edit_url = link.get("href", "")
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"edit_url": edit_url, "token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(self._service_url) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
