import asyncio, os
import pytest
from picard.adapters.f_i_express_note_adapter import FIExpressNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("F_I_EXPRESS_TOKEN"),
    reason="F_I_EXPRESS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("F_I_EXPRESS_TOKEN"), reason="F_I_EXPRESS_TOKEN not set")

def test_f_i_express_note_round_trip():
    async def _run():
        a = FIExpressNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "f-i-express-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("F_I_EXPRESS_TOKEN"), reason="F_I_EXPRESS_TOKEN not set")

def test_f_i_express_note_health():
    async def _run():
        a = FIExpressNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
