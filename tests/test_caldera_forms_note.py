import asyncio, os
import pytest
from picard.adapters.caldera_forms_note_adapter import CalderaFormsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CALDERA_FORMS_TOKEN"),
    reason="CALDERA_FORMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CALDERA_FORMS_TOKEN"), reason="CALDERA_FORMS_TOKEN not set")


def test_caldera_forms_note_round_trip():
    async def _run():
        a = CalderaFormsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "caldera-forms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CALDERA_FORMS_TOKEN"), reason="CALDERA_FORMS_TOKEN not set")


def test_caldera_forms_note_health():
    async def _run():
        a = CalderaFormsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
