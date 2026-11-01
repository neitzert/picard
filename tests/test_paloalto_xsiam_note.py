import asyncio, os
import pytest
from picard.adapters.paloalto_xsiam_note_adapter import PaloaltoXsiamNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PALOALTO_XSIAM_TOKEN"),
    reason="PALOALTO_XSIAM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PALOALTO_XSIAM_TOKEN"), reason="PALOALTO_XSIAM_TOKEN not set")


def test_paloalto_xsiam_note_round_trip():
    async def _run():
        a = PaloaltoXsiamNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "paloalto-xsiam-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PALOALTO_XSIAM_TOKEN"), reason="PALOALTO_XSIAM_TOKEN not set")


def test_paloalto_xsiam_note_health():
    async def _run():
        a = PaloaltoXsiamNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
