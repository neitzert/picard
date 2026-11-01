import asyncio, os
import pytest
from picard.adapters.julia_project_note_adapter import JuliaProjectNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JULIA_PROJECT_TOKEN"),
    reason="JULIA_PROJECT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("JULIA_PROJECT_TOKEN"), reason="JULIA_PROJECT_TOKEN not set")

def test_julia_project_note_round_trip():
    async def _run():
        a = JuliaProjectNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "julia-project-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("JULIA_PROJECT_TOKEN"), reason="JULIA_PROJECT_TOKEN not set")

def test_julia_project_note_health():
    async def _run():
        a = JuliaProjectNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
