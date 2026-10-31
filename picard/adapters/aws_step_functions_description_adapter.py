"""
aws-step-functions-description adapter -- stores chunks in AWS Step Functions state machine description.

Uses local JSON stub storage; live write uses boto3 stepfunctions create_state_machine.
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "aws-step-functions-description"


class AwsStepFunctionsDescriptionAdapter(Adapter):
    """Store chunks as AWS Step Functions state machine description."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 256) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=20,
            tags={"substrate": "cloud-description", "provider": "aws"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> str:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.json"
            p.write_text(json.dumps({"chunk": encoded_chunk, "token": tok}), "utf-8")
            return f"{_NAME}://{p}"
        loc = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = json.loads(await asyncio.to_thread(p.read_text, "utf-8"))
        return data["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
            for f in self._dir.glob("*.json")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def close(self) -> None:
        pass
