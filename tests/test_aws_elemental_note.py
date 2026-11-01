import asyncio, os
import pytest
from picard.adapters.aws_elemental_note_adapter import AwsElementalNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_ELEMENTAL_TOKEN"),
    reason="AWS_ELEMENTAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AWS_ELEMENTAL_TOKEN"), reason="AWS_ELEMENTAL_TOKEN not set")


def test_aws_elemental_note_round_trip():
    async def _run():
        a = AwsElementalNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aws-elemental-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AWS_ELEMENTAL_TOKEN"), reason="AWS_ELEMENTAL_TOKEN not set")


def test_aws_elemental_note_health():
    async def _run():
        a = AwsElementalNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
