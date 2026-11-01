import asyncio, os
import pytest
from picard.adapters.atlassian_jira_service_note_adapter import AtlassianJiraServiceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ATLASSIAN_JIRA_SERVICE_TOKEN"),
    reason="ATLASSIAN_JIRA_SERVICE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ATLASSIAN_JIRA_SERVICE_TOKEN"), reason="ATLASSIAN_JIRA_SERVICE_TOKEN not set")


def test_atlassian_jira_service_note_round_trip():
    async def _run():
        a = AtlassianJiraServiceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "atlassian-jira-service-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ATLASSIAN_JIRA_SERVICE_TOKEN"), reason="ATLASSIAN_JIRA_SERVICE_TOKEN not set")


def test_atlassian_jira_service_note_health():
    async def _run():
        a = AtlassianJiraServiceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
