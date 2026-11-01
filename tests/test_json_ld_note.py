import asyncio, os
import pytest
from picard.adapters.json_ld_note_adapter import JsonLdNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JSON_LD_TOKEN"),
    reason="JSON_LD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JSON_LD_TOKEN"), reason="JSON_LD_TOKEN not set")


def test_json_ld_note_round_trip():
    async def _run():
        a = JsonLdNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "json-ld-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JSON_LD_TOKEN"), reason="JSON_LD_TOKEN not set")


def test_json_ld_note_health():
    async def _run():
        a = JsonLdNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
