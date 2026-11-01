import asyncio, os
import pytest
from picard.adapters.windows_registry_sv_note_adapter import WindowsRegistrySvNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WINDOWS_REGISTRY_SV_TOKEN"),
    reason="WINDOWS_REGISTRY_SV_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WINDOWS_REGISTRY_SV_TOKEN"), reason="WINDOWS_REGISTRY_SV_TOKEN not set")

def test_windows_registry_sv_note_round_trip():
    async def _run():
        a = WindowsRegistrySvNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "windows-registry-sv-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WINDOWS_REGISTRY_SV_TOKEN"), reason="WINDOWS_REGISTRY_SV_TOKEN not set")

def test_windows_registry_sv_note_health():
    async def _run():
        a = WindowsRegistrySvNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
