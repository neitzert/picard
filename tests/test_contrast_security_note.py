import asyncio, os
import pytest
from picard.adapters.contrast_security_note_adapter import ContrastSecurityNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CONTRAST_SECURITY_TOKEN"),
    reason="CONTRAST_SECURITY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CONTRAST_SECURITY_TOKEN"), reason="CONTRAST_SECURITY_TOKEN not set")


def test_contrast_security_note_round_trip():
    async def _run():
        a = ContrastSecurityNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "contrast-security-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CONTRAST_SECURITY_TOKEN"), reason="CONTRAST_SECURITY_TOKEN not set")


def test_contrast_security_note_health():
    async def _run():
        a = ContrastSecurityNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
