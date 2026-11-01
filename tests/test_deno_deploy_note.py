import asyncio, os
import pytest
from picard.adapters.deno_deploy_note_adapter import DenoDeployNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DENO_DEPLOY_TOKEN"),
    reason="DENO_DEPLOY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DENO_DEPLOY_TOKEN"), reason="DENO_DEPLOY_TOKEN not set")


def test_deno_deploy_note_round_trip():
    async def _run():
        a = DenoDeployNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "deno-deploy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DENO_DEPLOY_TOKEN"), reason="DENO_DEPLOY_TOKEN not set")


def test_deno_deploy_note_health():
    async def _run():
        a = DenoDeployNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
