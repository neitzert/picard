import asyncio, os
import pytest
from picard.adapters.digitalocean_spaces_note_adapter import DigitaloceanSpacesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DIGITALOCEAN_SPACES_TOKEN"),
    reason="DIGITALOCEAN_SPACES_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DIGITALOCEAN_SPACES_TOKEN"), reason="DIGITALOCEAN_SPACES_TOKEN not set")


def test_digitalocean_spaces_note_round_trip():
    async def _run():
        a = DigitaloceanSpacesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "digitalocean-spaces-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DIGITALOCEAN_SPACES_TOKEN"), reason="DIGITALOCEAN_SPACES_TOKEN not set")


def test_digitalocean_spaces_note_health():
    async def _run():
        a = DigitaloceanSpacesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
