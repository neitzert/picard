import asyncio, os
import pytest
from picard.adapters.deployment_manager_note_adapter import DeploymentManagerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DEPLOYMENT_MANAGER_TOKEN"),
    reason="DEPLOYMENT_MANAGER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DEPLOYMENT_MANAGER_TOKEN"), reason="DEPLOYMENT_MANAGER_TOKEN not set")


def test_deployment_manager_note_round_trip():
    async def _run():
        a = DeploymentManagerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "deployment-manager-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DEPLOYMENT_MANAGER_TOKEN"), reason="DEPLOYMENT_MANAGER_TOKEN not set")


def test_deployment_manager_note_health():
    async def _run():
        a = DeploymentManagerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
