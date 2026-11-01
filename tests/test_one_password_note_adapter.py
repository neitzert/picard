import asyncio, os
import pytest
from picard.adapters.one_password_note_adapter import OnePasswordNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ONE_PASSWORD_TOKEN"),
    reason="ONE_PASSWORD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ONE_PASSWORD_TOKEN"), reason="ONE_PASSWORD_TOKEN not set")


def test_one_password_note_round_trip():
    async def _run():
        a = OnePasswordNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "one-password-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ONE_PASSWORD_TOKEN"), reason="ONE_PASSWORD_TOKEN not set")


def test_one_password_note_health():
    async def _run():
        a = OnePasswordNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
