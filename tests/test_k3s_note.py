import asyncio, os
import pytest
from picard.adapters.k3s_note_adapter import K3sNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("K3S_TOKEN"),
    reason="K3S_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("K3S_TOKEN"), reason="K3S_TOKEN not set")


def test_k3s_note_round_trip():
    async def _run():
        a = K3sNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "k3s-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("K3S_TOKEN"), reason="K3S_TOKEN not set")


def test_k3s_note_health():
    async def _run():
        a = K3sNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
