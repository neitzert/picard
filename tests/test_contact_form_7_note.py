import asyncio, os
import pytest
from picard.adapters.contact_form_7_note_adapter import ContactForm7NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CONTACT_FORM_7_TOKEN"),
    reason="CONTACT_FORM_7_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CONTACT_FORM_7_TOKEN"), reason="CONTACT_FORM_7_TOKEN not set")


def test_contact_form_7_note_round_trip():
    async def _run():
        a = ContactForm7NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "contact-form-7-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CONTACT_FORM_7_TOKEN"), reason="CONTACT_FORM_7_TOKEN not set")


def test_contact_form_7_note_health():
    async def _run():
        a = ContactForm7NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
