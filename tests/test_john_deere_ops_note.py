import asyncio, os
import pytest
from picard.adapters.john_deere_ops_note_adapter import JohnDeereOpsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JOHN_DEERE_OPS_TOKEN"),
    reason="JOHN_DEERE_OPS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JOHN_DEERE_OPS_TOKEN"), reason="JOHN_DEERE_OPS_TOKEN not set")


def test_john_deere_ops_note_round_trip():
    async def _run():
        a = JohnDeereOpsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "john-deere-ops-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JOHN_DEERE_OPS_TOKEN"), reason="JOHN_DEERE_OPS_TOKEN not set")


def test_john_deere_ops_note_health():
    async def _run():
        a = JohnDeereOpsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
