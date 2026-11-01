"""HuggingFace model card adapter -- stores chunks in model README.md YAML frontmatter.

Distinct from huggingface_dataset_card_adapter (which targets datasets).
This adapter targets model repositories.

Requires: huggingface_hub
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "huggingface-model-card"
_HF_API = "https://huggingface.co/api"
_API_DOCS_URL  = "https://huggingface.co/docs/hub/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4b99635a0fcce213"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HuggingfaceModelCardAdapter(Adapter):

    def __init__(self, *, hf_token: str = "", repo_id: str = "") -> None:
        self._hf_token = hf_token
        self._repo_id = repo_id
        self._reg: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            tags={"substrate": "huggingface", "type": "model-card"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _write():
            from huggingface_hub import HfApi, ModelCard, ModelCardData
            api = HfApi(token=self._hf_token)
            try:
                card = ModelCard.load(self._repo_id, token=self._hf_token)
                content = card.content
            except Exception:
                content = "---\n---\n# Model\n"

            # Embed chunk as a YAML frontmatter field
            chunk_field = f"picard_{token}: \"{encoded_chunk}\""
            manifest_field = f"picard_manifest_{token}: \"{manifest_id}\""

            if content.startswith("---"):
                # Insert before closing ---
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    new_front = parts[1].rstrip() + f"\n{chunk_field}\n{manifest_field}\n"
                    content = f"---{new_front}---{parts[2]}"
            else:
                content = f"---\n{chunk_field}\n{manifest_field}\n---\n" + content

            api.upload_file(
                path_or_fileobj=content.encode(),
                path_in_repo="README.md",
                repo_id=self._repo_id,
                token=self._hf_token,
                commit_message=f"picard: store chunk {token}",
            )

        await asyncio.to_thread(_write)
        self._reg[token] = encoded_chunk
        loc = json.dumps({"repo_id": self._repo_id, "token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]

        def _read():
            from huggingface_hub import HfApi
            api = HfApi(token=self._hf_token)
            readme = api.hf_hub_download(
                repo_id=loc["repo_id"],
                filename="README.md",
                token=self._hf_token,
            )
            with open(readme) as f:
                content = f.read()
            m = re.search(rf'picard_{token}:\s+"([^"]+)"', content)
            if m:
                return m.group(1)
            raise KeyError(f"chunk {token} not found in model card")

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]
        self._reg.pop(token, None)

        def _delete():
            from huggingface_hub import HfApi, ModelCard
            api = HfApi(token=self._hf_token)
            card = ModelCard.load(loc["repo_id"], token=self._hf_token)
            content = card.content
            content = re.sub(rf'\npicard_{token}:[^\n]+', '', content)
            content = re.sub(rf'\npicard_manifest_{token}:[^\n]+', '', content)
            api.upload_file(
                path_or_fileobj=content.encode(),
                path_in_repo="README.md",
                repo_id=loc["repo_id"],
                token=self._hf_token,
                commit_message=f"picard: delete chunk {token}",
            )

        await asyncio.to_thread(_delete)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            from huggingface_hub import HfApi, ModelCard
            card = ModelCard.load(self._repo_id, token=self._hf_token)
            content = card.content
            refs = []
            for m in re.finditer(r'picard_manifest_(\w+):\s+"([^"]+)"', content):
                token, mid = m.group(1), m.group(2)
                if mid == manifest_id:
                    loc = json.dumps({"repo_id": self._repo_id, "token": token})
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        try:
            import huggingface_hub  # noqa: F401
            return True
        except ImportError:
            return False
