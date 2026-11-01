import asyncio, os
import pytest
from picard.adapters.aws_elasticbeanstalk_note_adapter import AwsElasticbeanstalkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_ELASTICBEANSTALK_TOKEN"),
    reason="AWS_ELASTICBEANSTALK_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AWS_ELASTICBEANSTALK_TOKEN"), reason="AWS_ELASTICBEANSTALK_TOKEN not set")

def test_aws_elasticbeanstalk_note_round_trip():
    async def _run():
        a = AwsElasticbeanstalkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aws-elasticbeanstalk-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AWS_ELASTICBEANSTALK_TOKEN"), reason="AWS_ELASTICBEANSTALK_TOKEN not set")

def test_aws_elasticbeanstalk_note_health():
    async def _run():
        a = AwsElasticbeanstalkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
