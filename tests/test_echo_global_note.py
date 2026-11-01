import asyncio, os
import pytest
from picard.adapters.echo_global_note_adapter import EchoGlobalNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ECHO_GLOBAL_TOKEN"),
    reason="ECHO_GLOBAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ECHO_GLOBAL_TOKEN"), reason="ECHO_GLOBAL_TOKEN not set")


def test_echo_global_note_round_trip():
    async def _run():
        a = EchoGlobalNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "echo-global-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ECHO_GLOBAL_TOKEN"), reason="ECHO_GLOBAL_TOKEN not set")


def test_echo_global_note_health():
    async def _run():
        a = EchoGlobalNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
