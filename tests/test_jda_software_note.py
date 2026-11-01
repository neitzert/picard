import asyncio, os
import pytest
from picard.adapters.jda_software_note_adapter import JdaSoftwareNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JDA_SOFTWARE_TOKEN"),
    reason="JDA_SOFTWARE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JDA_SOFTWARE_TOKEN"), reason="JDA_SOFTWARE_TOKEN not set")


def test_jda_software_note_round_trip():
    async def _run():
        a = JdaSoftwareNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "jda-software-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JDA_SOFTWARE_TOKEN"), reason="JDA_SOFTWARE_TOKEN not set")


def test_jda_software_note_health():
    async def _run():
        a = JdaSoftwareNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
