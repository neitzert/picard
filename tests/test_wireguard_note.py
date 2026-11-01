import asyncio, os
import pytest
from picard.adapters.wireguard_note_adapter import WireguardNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WG_INTERFACE"),
    reason="WG_INTERFACE not set",
)



@pytest.mark.skipif(not os.getenv("WIREGUARD_TOKEN"), reason="WIREGUARD_TOKEN not set")


def test_wireguard_note_round_trip():
    async def _run():
        a = WireguardNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wireguard-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WIREGUARD_TOKEN"), reason="WIREGUARD_TOKEN not set")


def test_wireguard_note_health():
    async def _run():
        a = WireguardNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
