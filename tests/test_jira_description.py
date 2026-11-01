import asyncio, os
import pytest
from picard.adapters.jira_description_adapter import JiraDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JIRA_TOKEN"),
    reason="JIRA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JIRA_TOKEN"), reason="JIRA_TOKEN not set")


def test_jira_description_round_trip():
    async def _run():
        a = JiraDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "jira-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JIRA_TOKEN"), reason="JIRA_TOKEN not set")


def test_jira_description_health():
    async def _run():
        a = JiraDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
