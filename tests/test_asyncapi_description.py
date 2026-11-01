import asyncio, os
import pytest
from picard.adapters.asyncapi_description_adapter import AsyncapiDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ASYNCAPI_TOKEN"),
    reason="ASYNCAPI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ASYNCAPI_TOKEN"), reason="ASYNCAPI_TOKEN not set")


def test_asyncapi_description_round_trip():
    async def _run():
        a = AsyncapiDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "asyncapi-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ASYNCAPI_TOKEN"), reason="ASYNCAPI_TOKEN not set")


def test_asyncapi_description_health():
    async def _run():
        a = AsyncapiDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
