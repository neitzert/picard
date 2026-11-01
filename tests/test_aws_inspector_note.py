import asyncio, os
import pytest
from picard.adapters.aws_inspector_note_adapter import AwsInspectorNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("AWS_INSPECTOR_TOKEN"), reason="AWS_INSPECTOR_TOKEN not set")

def test_aws_inspector_note_round_trip():
    async def _run():
        a = AwsInspectorNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aws-inspector-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AWS_INSPECTOR_TOKEN"), reason="AWS_INSPECTOR_TOKEN not set")

def test_aws_inspector_note_health():
    async def _run():
        a = AwsInspectorNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
