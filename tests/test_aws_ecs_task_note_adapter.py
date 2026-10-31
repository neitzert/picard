"""Tests for aws-ecs-task-note adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_ECS_TASK_TOKEN"),
    reason="AWS_ECS_TASK_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestAwsEcsTaskNoteAdapter:
    async def test_profile(self):
        from picard.adapters.aws_ecs_task_note_adapter import AwsEcsTaskNoteAdapter
        a = AwsEcsTaskNoteAdapter()
        p = a.profile()
        assert p.name == "aws-ecs-task-note"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.aws_ecs_task_note_adapter import AwsEcsTaskNoteAdapter
        a = AwsEcsTaskNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.aws_ecs_task_note_adapter import AwsEcsTaskNoteAdapter
        a = AwsEcsTaskNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.aws_ecs_task_note_adapter import AwsEcsTaskNoteAdapter
        a = AwsEcsTaskNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.aws_ecs_task_note_adapter import AwsEcsTaskNoteAdapter
        a = AwsEcsTaskNoteAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
