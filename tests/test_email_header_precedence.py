import asyncio, os
import pytest
from picard.adapters.email_header_precedence_adapter import EmailHeaderPrecedenceAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EMAIL_HEADER_PRECEDENCE_TOKEN"),
    reason="EMAIL_HEADER_PRECEDENCE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EMAIL_HEADER_PRECEDENCE_TOKEN"), reason="EMAIL_HEADER_PRECEDENCE_TOKEN not set")


def test_email_header_precedence_round_trip():
    async def _run():
        a = EmailHeaderPrecedenceAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "email-header-precedence"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EMAIL_HEADER_PRECEDENCE_TOKEN"), reason="EMAIL_HEADER_PRECEDENCE_TOKEN not set")


def test_email_header_precedence_health():
    async def _run():
        a = EmailHeaderPrecedenceAdapter()
        assert await a.health_check()
    asyncio.run(_run())
