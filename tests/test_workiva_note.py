import asyncio, os
import pytest
from picard.adapters.workiva_note_adapter import WorkivaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WORKIVA_TOKEN"),
    reason="WORKIVA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WORKIVA_TOKEN"), reason="WORKIVA_TOKEN not set")


def test_workiva_note_round_trip():
    async def _run():
        a = WorkivaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "workiva-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WORKIVA_TOKEN"), reason="WORKIVA_TOKEN not set")


def test_workiva_note_health():
    async def _run():
        a = WorkivaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
