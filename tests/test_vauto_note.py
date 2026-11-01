import asyncio, os
import pytest, pytest
from picard.adapters.vauto_note_adapter import VautoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VAUTO_TOKEN"),
    reason="VAUTO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VAUTO_TOKEN"), reason="VAUTO_TOKEN not set")


def test_vauto_note_round_trip():
    async def _run():
        a = VautoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vauto-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VAUTO_TOKEN"), reason="VAUTO_TOKEN not set")


def test_vauto_note_health():
    async def _run():
        a = VautoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VAUTO_TOKEN"), reason="VAUTO_TOKEN not set")


def test_vauto_note_list():
    async def _run():
        a = VautoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "vauto-note" for r in chunks)
    asyncio.run(_run())
