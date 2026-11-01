import asyncio, os
import pytest
from picard.adapters.aws_systems_manager_note_adapter import AwsSystemsManagerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_SYSTEMS_MANAGER_TOKEN"),
    reason="AWS_SYSTEMS_MANAGER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AWS_SYSTEMS_MANAGER_TOKEN"), reason="AWS_SYSTEMS_MANAGER_TOKEN not set")

def test_aws_systems_manager_note_round_trip():
    async def _run():
        a = AwsSystemsManagerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aws-systems-manager-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AWS_SYSTEMS_MANAGER_TOKEN"), reason="AWS_SYSTEMS_MANAGER_TOKEN not set")

def test_aws_systems_manager_note_health():
    async def _run():
        a = AwsSystemsManagerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
