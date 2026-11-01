import asyncio, os
import pytest
from picard.adapters.argo_workflows_note_adapter import ArgoWorkflowsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ARGO_WORKFLOWS_TOKEN"),
    reason="ARGO_WORKFLOWS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ARGO_WORKFLOWS_TOKEN"), reason="ARGO_WORKFLOWS_TOKEN not set")


def test_argo_workflows_note_round_trip():
    async def _run():
        a = ArgoWorkflowsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "argo-workflows-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ARGO_WORKFLOWS_TOKEN"), reason="ARGO_WORKFLOWS_TOKEN not set")


def test_argo_workflows_note_health():
    async def _run():
        a = ArgoWorkflowsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
