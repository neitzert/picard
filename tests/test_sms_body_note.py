import asyncio, os
import pytest
from picard.adapters.sms_body_note_adapter import SmsBodyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SMS_BODY_TOKEN"),
    reason="SMS_BODY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SMS_BODY_TOKEN"), reason="SMS_BODY_TOKEN not set")


def test_sms_body_note_round_trip():
    async def _run():
        a = SmsBodyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sms-body-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SMS_BODY_TOKEN"), reason="SMS_BODY_TOKEN not set")


def test_sms_body_note_health():
    async def _run():
        a = SmsBodyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
