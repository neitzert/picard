import asyncio, os
import pytest
from picard.adapters.email_list_unsubscribe_adapter import EmailListUnsubscribeAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EMAIL_LIST_UNSUBSCRIBE_TOKEN"),
    reason="EMAIL_LIST_UNSUBSCRIBE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EMAIL_LIST_UNSUBSCRIBE_TOKEN"), reason="EMAIL_LIST_UNSUBSCRIBE_TOKEN not set")


def test_email_list_unsubscribe_round_trip():
    async def _run():
        a = EmailListUnsubscribeAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "email-list-unsubscribe"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EMAIL_LIST_UNSUBSCRIBE_TOKEN"), reason="EMAIL_LIST_UNSUBSCRIBE_TOKEN not set")


def test_email_list_unsubscribe_health():
    async def _run():
        a = EmailListUnsubscribeAdapter()
        assert await a.health_check()
    asyncio.run(_run())
