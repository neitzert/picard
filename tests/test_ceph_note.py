import asyncio, os
import pytest
from picard.adapters.ceph_note_adapter import CephNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CEPH_MON"),
    reason="CEPH_MON not set",
)


@pytest.mark.skipif(not os.getenv("CEPH_TOKEN"), reason="CEPH_TOKEN not set")

def test_ceph_note_round_trip():
    async def _run():
        a = CephNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ceph-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CEPH_TOKEN"), reason="CEPH_TOKEN not set")

def test_ceph_note_health():
    async def _run():
        a = CephNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
