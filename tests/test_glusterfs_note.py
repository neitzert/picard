import asyncio, os
import pytest
from picard.adapters.glusterfs_note_adapter import GlusterfsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GLUSTER_HOST"),
    reason="GLUSTER_HOST not set",
)


@pytest.mark.skipif(not os.getenv("GLUSTERFS_TOKEN"), reason="GLUSTERFS_TOKEN not set")

def test_glusterfs_note_round_trip():
    async def _run():
        a = GlusterfsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "glusterfs-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GLUSTERFS_TOKEN"), reason="GLUSTERFS_TOKEN not set")

def test_glusterfs_note_health():
    async def _run():
        a = GlusterfsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
