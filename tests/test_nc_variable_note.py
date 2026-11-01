import asyncio, os
import pytest
from picard.adapters.nc_variable_note_adapter import NcVariableNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NC_VARIABLE_TOKEN"),
    reason="NC_VARIABLE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NC_VARIABLE_TOKEN"), reason="NC_VARIABLE_TOKEN not set")


def test_nc_variable_note_round_trip():
    async def _run():
        a = NcVariableNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nc-variable-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NC_VARIABLE_TOKEN"), reason="NC_VARIABLE_TOKEN not set")


def test_nc_variable_note_health():
    async def _run():
        a = NcVariableNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
