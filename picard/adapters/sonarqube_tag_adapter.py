"""SonarQube adapter -- stores chunks as project tags.

SonarQube tags are comma-separated strings up to 200 chars each.
Chunks are base64url-encoded and split across multiple tags.

Requires: httpx
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "sonarqube-tag"
_API_DOCS_URL  = "https://docs.sonarsource.com/sonarqube/latest/extension-guide/web-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_TAG_PREFIX = "picard-"
_MAX_TAG_LEN = 200


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SonarqubeTagAdapter(Adapter):

    def __init__(
        self,
        *,
        sonar_url: str = "",
        sonar_token: str = "",
        project_key: str = "picard-store",
    ) -> None:
        self._sonar_url = sonar_url.rstrip("/")
        self._sonar_token = sonar_token
        self._project_key = project_key
        self._reg: dict[str, list[str]] = {}  # token -> tag list

    def _auth(self):
        # SonarQube uses token as username with empty password
        return (self._sonar_token, "")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=5000,
            persistent=True,
            ordered=False,
            tags={"substrate": "sonarqube", "type": "code-quality"},
        )

    def _encode_tags(self, token: str, encoded_chunk: str, manifest_id: str) -> list[str]:
        # Tag format: picard-{token}-{idx}-{slice}
        # Max usable len per tag: _MAX_TAG_LEN - len(f"picard-{token}-99-") = ~170 chars
        prefix_len = len(f"picard-{token}-99-")
        slice_size = _MAX_TAG_LEN - prefix_len
        slices = [encoded_chunk[i:i + slice_size] for i in range(0, len(encoded_chunk), slice_size)]
        tags = [f"picard-{token}-{i}-{s}" for i, s in enumerate(slices)]
        # Add manifest tag
        tags.append(f"picard-manifest-{manifest_id}-{token}")
        return tags

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import httpx
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        new_tags = self._encode_tags(token, encoded_chunk, manifest_id)

        # Get current tags
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.get(
                f"{self._sonar_url}/api/project_tags/search",
                params={"project": self._project_key, "ps": 500},
                timeout=10,
            )
            r.raise_for_status()
            current_tags = [t["name"] for t in r.json().get("tags", [])]

        # Add new tags
        all_tags = list(set(current_tags + new_tags))
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.post(
                f"{self._sonar_url}/api/project_tags/set",
                params={"project": self._project_key, "tags": ",".join(all_tags)},
                timeout=10,
            )
            r.raise_for_status()

        self._reg[token] = new_tags
        loc = json.dumps({"project": self._project_key, "token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import httpx
        loc = json.loads(ref.location)
        token = loc["token"]

        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.get(
                f"{self._sonar_url}/api/project_tags/search",
                params={"project": loc["project"], "q": f"picard-{token}-", "ps": 500},
                timeout=10,
            )
            r.raise_for_status()
            tags = [t["name"] for t in r.json().get("tags", []) if f"picard-{token}-" in t["name"] and "-manifest-" not in t["name"]]

        # Sort by index and reassemble
        indexed = []
        for tag in tags:
            parts = tag.split("-", 4)
            if len(parts) >= 5:
                try:
                    idx = int(parts[3])
                    indexed.append((idx, parts[4]))
                except ValueError:
                    pass
        indexed.sort()
        return "".join(s for _, s in indexed)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import httpx
        loc = json.loads(ref.location)
        token = loc["token"]

        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.get(
                f"{self._sonar_url}/api/project_tags/search",
                params={"project": loc["project"], "ps": 500},
                timeout=10,
            )
            r.raise_for_status()
            remaining = [t["name"] for t in r.json().get("tags", []) if f"picard-{token}" not in t["name"]]
            r2 = await client.post(
                f"{self._sonar_url}/api/project_tags/set",
                params={"project": loc["project"], "tags": ",".join(remaining)},
                timeout=10,
            )
            r2.raise_for_status()

        self._reg.pop(token, None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import httpx
        async with httpx.AsyncClient(auth=self._auth()) as client:
            r = await client.get(
                f"{self._sonar_url}/api/project_tags/search",
                params={"project": self._project_key, "q": f"picard-manifest-{manifest_id}-", "ps": 500},
                timeout=10,
            )
            r.raise_for_status()
            refs = []
            for tag_obj in r.json().get("tags", []):
                tag = tag_obj["name"]
                if f"picard-manifest-{manifest_id}-" in tag:
                    token = tag.split(f"picard-manifest-{manifest_id}-", 1)[1]
                    loc = json.dumps({"project": self._project_key, "token": token})
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return refs

    async def health_check(self) -> bool:
        try:
            import httpx
            async with httpx.AsyncClient(auth=self._auth()) as client:
                r = await client.get(f"{self._sonar_url}/api/system/status", timeout=5)
                return r.status_code < 500
        except Exception:
            return False
