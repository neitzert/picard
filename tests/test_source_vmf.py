import asyncio, os
import pytest
from picard.adapters.source_vmf_adapter import SourceVmfAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SOURCE_VMF_TOKEN"),
    reason="SOURCE_VMF_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SOURCE_VMF_TOKEN"), reason="SOURCE_VMF_TOKEN not set")


def test_source_vmf_round_trip():
    async def _run():
        a = SourceVmfAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "source-vmf"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SOURCE_VMF_TOKEN"), reason="SOURCE_VMF_TOKEN not set")


def test_source_vmf_health():
    async def _run():
        a = SourceVmfAdapter()
        assert await a.health_check()
    asyncio.run(_run())
