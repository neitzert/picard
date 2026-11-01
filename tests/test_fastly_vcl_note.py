import asyncio, os
import pytest
from picard.adapters.fastly_vcl_note_adapter import FastlyVclNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FASTLY_VCL_TOKEN"),
    reason="FASTLY_VCL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FASTLY_VCL_TOKEN"), reason="FASTLY_VCL_TOKEN not set")


def test_fastly_vcl_note_round_trip():
    async def _run():
        a = FastlyVclNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fastly-vcl-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FASTLY_VCL_TOKEN"), reason="FASTLY_VCL_TOKEN not set")


def test_fastly_vcl_note_health():
    async def _run():
        a = FastlyVclNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
