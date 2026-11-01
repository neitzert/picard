import asyncio, os
import pytest
from picard.adapters.nfs_export_note_adapter import NfsExportNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NFS_HOST"),
    reason="NFS_HOST not set",
)


@pytest.mark.skipif(not os.getenv("NFS_EXPORT_TOKEN"), reason="NFS_EXPORT_TOKEN not set")

def test_nfs_export_note_round_trip():
    async def _run():
        a = NfsExportNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nfs-export-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NFS_EXPORT_TOKEN"), reason="NFS_EXPORT_TOKEN not set")

def test_nfs_export_note_health():
    async def _run():
        a = NfsExportNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
