import asyncio, os
import pytest
from picard.adapters.cognito_forms_note_adapter import CognitoFormsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COGNITO_FORMS_TOKEN"),
    reason="COGNITO_FORMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COGNITO_FORMS_TOKEN"), reason="COGNITO_FORMS_TOKEN not set")


def test_cognito_forms_note_round_trip():
    async def _run():
        a = CognitoFormsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cognito-forms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COGNITO_FORMS_TOKEN"), reason="COGNITO_FORMS_TOKEN not set")


def test_cognito_forms_note_health():
    async def _run():
        a = CognitoFormsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
