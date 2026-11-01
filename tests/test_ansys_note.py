import asyncio, os
import pytest
from picard.adapters.ansys_note_adapter import AnsysNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ANSYS_TOKEN"),
    reason="ANSYS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ANSYS_TOKEN"), reason="ANSYS_TOKEN not set")

def test_ansys_note_round_trip():
    async def _run():
        a = AnsysNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ansys-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ANSYS_TOKEN"), reason="ANSYS_TOKEN not set")

def test_ansys_note_health():
    async def _run():
        a = AnsysNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
