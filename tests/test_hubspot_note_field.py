import asyncio, os
import pytest, pytest
from picard.adapters.hubspot_note_field_adapter import HubspotNoteFieldAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HUBSPOT_FIELD_TOKEN"),
    reason="HUBSPOT_FIELD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HUBSPOT_FIELD_TOKEN"), reason="HUBSPOT_FIELD_TOKEN not set")


def test_hubspot_note_field_round_trip():
    async def _run():
        a = HubspotNoteFieldAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hubspot-note-field"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HUBSPOT_FIELD_TOKEN"), reason="HUBSPOT_FIELD_TOKEN not set")


def test_hubspot_note_field_health():
    async def _run():
        a = HubspotNoteFieldAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HUBSPOT_FIELD_TOKEN"), reason="HUBSPOT_FIELD_TOKEN not set")


def test_hubspot_note_field_list():
    async def _run():
        a = HubspotNoteFieldAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "hubspot-note-field" for r in chunks)
    asyncio.run(_run())
