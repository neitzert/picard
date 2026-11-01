import asyncio, os
import pytest
from picard.adapters.taskwarrior_annotation_adapter import TaskwarriorAnnotationAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TASKWARRIOR_ANNOTATION_TOKEN"),
    reason="TASKWARRIOR_ANNOTATION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TASKWARRIOR_ANNOTATION_TOKEN"), reason="TASKWARRIOR_ANNOTATION_TOKEN not set")


def test_taskwarrior_annotation_round_trip():
    async def _run():
        a = TaskwarriorAnnotationAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "taskwarrior-annotation"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TASKWARRIOR_ANNOTATION_TOKEN"), reason="TASKWARRIOR_ANNOTATION_TOKEN not set")


def test_taskwarrior_annotation_health():
    async def _run():
        a = TaskwarriorAnnotationAdapter()
        assert await a.health_check()
    asyncio.run(_run())
