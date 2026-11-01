import asyncio, os
import pytest
from picard.adapters.skuvault_note_adapter import SkuvaultNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VAULT_ADDR"),
    reason="VAULT_ADDR not set",
)



@pytest.mark.skipif(not os.getenv("SKUVAULT_TOKEN"), reason="SKUVAULT_TOKEN not set")


def test_skuvault_note_round_trip():
    async def _run():
        a = SkuvaultNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "skuvault-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SKUVAULT_TOKEN"), reason="SKUVAULT_TOKEN not set")


def test_skuvault_note_health():
    async def _run():
        a = SkuvaultNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
