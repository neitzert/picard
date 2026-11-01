import asyncio, os
import pytest
from picard.adapters.vulkan_note_adapter import VulkanNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VULKAN_TOKEN"),
    reason="VULKAN_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("VULKAN_TOKEN"), reason="VULKAN_TOKEN not set")

def test_vulkan_note_round_trip():
    async def _run():
        a = VulkanNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vulkan-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("VULKAN_TOKEN"), reason="VULKAN_TOKEN not set")

def test_vulkan_note_health():
    async def _run():
        a = VulkanNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
