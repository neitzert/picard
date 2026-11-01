import asyncio, os
import pytest
from picard.adapters.ms_dynamics365_note_adapter import MsDynamics365NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MS_DYNAMICS365_TOKEN"),
    reason="MS_DYNAMICS365_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MS_DYNAMICS365_TOKEN"), reason="MS_DYNAMICS365_TOKEN not set")


def test_ms_dynamics365_note_round_trip():
    async def _run():
        a = MsDynamics365NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ms-dynamics365-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MS_DYNAMICS365_TOKEN"), reason="MS_DYNAMICS365_TOKEN not set")


def test_ms_dynamics365_note_health():
    async def _run():
        a = MsDynamics365NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
