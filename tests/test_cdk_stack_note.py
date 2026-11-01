import asyncio, os
import pytest
from picard.adapters.cdk_stack_note_adapter import CdkStackNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CDK_STACK_TOKEN"),
    reason="CDK_STACK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CDK_STACK_TOKEN"), reason="CDK_STACK_TOKEN not set")


def test_cdk_stack_note_round_trip():
    async def _run():
        a = CdkStackNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cdk-stack-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CDK_STACK_TOKEN"), reason="CDK_STACK_TOKEN not set")


def test_cdk_stack_note_health():
    async def _run():
        a = CdkStackNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
