import asyncio, os
import pytest
from picard.adapters.backup_exec_note_adapter import BackupExecNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BACKUP_EXEC_TOKEN"),
    reason="BACKUP_EXEC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BACKUP_EXEC_TOKEN"), reason="BACKUP_EXEC_TOKEN not set")


def test_backup_exec_note_round_trip():
    async def _run():
        a = BackupExecNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "backup-exec-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BACKUP_EXEC_TOKEN"), reason="BACKUP_EXEC_TOKEN not set")


def test_backup_exec_note_health():
    async def _run():
        a = BackupExecNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
