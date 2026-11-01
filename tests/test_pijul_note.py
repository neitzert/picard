import asyncio, os
import pytest
from picard.adapters.pijul_note_adapter import PijulNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PIJUL_TOKEN"),
    reason="PIJUL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PIJUL_TOKEN"), reason="PIJUL_TOKEN not set")


def test_pijul_note_round_trip():
    async def _run():
        a = PijulNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pijul-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PIJUL_TOKEN"), reason="PIJUL_TOKEN not set")


def test_pijul_note_health():
    async def _run():
        a = PijulNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
