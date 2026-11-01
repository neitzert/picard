import asyncio, os
import pytest
from picard.adapters.google_workspace_note_adapter import GoogleWorkspaceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GOOGLE_WORKSPACE_TOKEN"),
    reason="GOOGLE_WORKSPACE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GOOGLE_WORKSPACE_TOKEN"), reason="GOOGLE_WORKSPACE_TOKEN not set")

def test_google_workspace_note_round_trip():
    async def _run():
        a = GoogleWorkspaceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "google-workspace-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GOOGLE_WORKSPACE_TOKEN"), reason="GOOGLE_WORKSPACE_TOKEN not set")

def test_google_workspace_note_health():
    async def _run():
        a = GoogleWorkspaceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
