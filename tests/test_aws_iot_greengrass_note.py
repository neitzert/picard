import asyncio, os
import pytest
from picard.adapters.aws_iot_greengrass_note_adapter import AwsIotGreengrassNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_IOT_GREENGRASS_TOKEN"),
    reason="AWS_IOT_GREENGRASS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AWS_IOT_GREENGRASS_TOKEN"), reason="AWS_IOT_GREENGRASS_TOKEN not set")

def test_aws_iot_greengrass_note_round_trip():
    async def _run():
        a = AwsIotGreengrassNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aws-iot-greengrass-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AWS_IOT_GREENGRASS_TOKEN"), reason="AWS_IOT_GREENGRASS_TOKEN not set")

def test_aws_iot_greengrass_note_health():
    async def _run():
        a = AwsIotGreengrassNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
