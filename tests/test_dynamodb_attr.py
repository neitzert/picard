import asyncio, os
import pytest
from picard.adapters.dynamodb_attr_adapter import DynamodbAttrAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AWS_ACCESS_KEY_ID"),
    reason="AWS_ACCESS_KEY_ID not set",
)



@pytest.mark.skipif(not os.getenv("DYNAMODB_ATTR_TOKEN"), reason="DYNAMODB_ATTR_TOKEN not set")


def test_dynamodb_attr_round_trip():
    async def _run():
        a = DynamodbAttrAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dynamodb-attr"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DYNAMODB_ATTR_TOKEN"), reason="DYNAMODB_ATTR_TOKEN not set")


def test_dynamodb_attr_health():
    async def _run():
        a = DynamodbAttrAdapter()
        assert await a.health_check()
    asyncio.run(_run())
