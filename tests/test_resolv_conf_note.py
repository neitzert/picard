import asyncio, os
import pytest
from picard.adapters.resolv_conf_note_adapter import ResolvConfNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RESOLV_CONF_TOKEN"),
    reason="RESOLV_CONF_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RESOLV_CONF_TOKEN"), reason="RESOLV_CONF_TOKEN not set")

def test_resolv_conf_note_round_trip():
    async def _run():
        a = ResolvConfNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "resolv-conf-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RESOLV_CONF_TOKEN"), reason="RESOLV_CONF_TOKEN not set")

def test_resolv_conf_note_health():
    async def _run():
        a = ResolvConfNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
