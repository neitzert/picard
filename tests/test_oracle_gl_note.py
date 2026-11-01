import asyncio, os
import pytest
from picard.adapters.oracle_gl_note_adapter import OracleGlNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ORACLE_GL_TOKEN"),
    reason="ORACLE_GL_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ORACLE_GL_TOKEN"), reason="ORACLE_GL_TOKEN not set")

def test_oracle_gl_note_round_trip():
    async def _run():
        a = OracleGlNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "oracle-gl-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ORACLE_GL_TOKEN"), reason="ORACLE_GL_TOKEN not set")

def test_oracle_gl_note_health():
    async def _run():
        a = OracleGlNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
