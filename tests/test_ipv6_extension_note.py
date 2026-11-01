import asyncio, os
import pytest
from picard.adapters.ipv6_extension_note_adapter import Ipv6ExtensionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IPV6_EXTENSION_TOKEN"),
    reason="IPV6_EXTENSION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IPV6_EXTENSION_TOKEN"), reason="IPV6_EXTENSION_TOKEN not set")


def test_ipv6_extension_note_round_trip():
    async def _run():
        a = Ipv6ExtensionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ipv6-extension-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IPV6_EXTENSION_TOKEN"), reason="IPV6_EXTENSION_TOKEN not set")


def test_ipv6_extension_note_health():
    async def _run():
        a = Ipv6ExtensionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
