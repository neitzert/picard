import asyncio, os
import pytest
from picard.adapters.source_vmt_adapter import SourceVmtAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SOURCE_VMT_TOKEN"),
    reason="SOURCE_VMT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SOURCE_VMT_TOKEN"), reason="SOURCE_VMT_TOKEN not set")


def test_source_vmt_round_trip():
    async def _run():
        a = SourceVmtAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "source-vmt"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SOURCE_VMT_TOKEN"), reason="SOURCE_VMT_TOKEN not set")


def test_source_vmt_health():
    async def _run():
        a = SourceVmtAdapter()
        assert await a.health_check()
    asyncio.run(_run())
