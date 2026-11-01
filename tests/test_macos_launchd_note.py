import asyncio, os
import pytest
from picard.adapters.macos_launchd_note_adapter import MacosLaunchdNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MACOS_LAUNCHD_TOKEN"),
    reason="MACOS_LAUNCHD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MACOS_LAUNCHD_TOKEN"), reason="MACOS_LAUNCHD_TOKEN not set")

def test_macos_launchd_note_round_trip():
    async def _run():
        a = MacosLaunchdNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "macos-launchd-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MACOS_LAUNCHD_TOKEN"), reason="MACOS_LAUNCHD_TOKEN not set")

def test_macos_launchd_note_health():
    async def _run():
        a = MacosLaunchdNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
