import asyncio, os
import pytest
from picard.adapters.nim_config_note_adapter import NimConfigNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NIM_CONFIG_TOKEN"),
    reason="NIM_CONFIG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("NIM_CONFIG_TOKEN"), reason="NIM_CONFIG_TOKEN not set")

def test_nim_config_note_round_trip():
    async def _run():
        a = NimConfigNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nim-config-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NIM_CONFIG_TOKEN"), reason="NIM_CONFIG_TOKEN not set")

def test_nim_config_note_health():
    async def _run():
        a = NimConfigNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
