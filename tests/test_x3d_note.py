import asyncio, os
import pytest
from picard.adapters.x3d_note_adapter import X3dNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("X3D_TOKEN"),
    reason="X3D_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("X3D_TOKEN"), reason="X3D_TOKEN not set")


def test_x3d_note_round_trip():
    async def _run():
        a = X3dNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "x3d-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("X3D_TOKEN"), reason="X3D_TOKEN not set")


def test_x3d_note_health():
    async def _run():
        a = X3dNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
