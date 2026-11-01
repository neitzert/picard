import asyncio, os
import pytest
from picard.adapters.ros2_note_adapter import Ros2NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ROS2_TOKEN"),
    reason="ROS2_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ROS2_TOKEN"), reason="ROS2_TOKEN not set")

def test_ros2_note_round_trip():
    async def _run():
        a = Ros2NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ros2-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ROS2_TOKEN"), reason="ROS2_TOKEN not set")

def test_ros2_note_health():
    async def _run():
        a = Ros2NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
