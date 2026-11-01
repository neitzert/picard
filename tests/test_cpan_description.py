import asyncio, os
import pytest
from picard.adapters.cpan_description_adapter import CpanDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CPAN_TOKEN"),
    reason="CPAN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CPAN_TOKEN"), reason="CPAN_TOKEN not set")


def test_cpan_description_round_trip():
    async def _run():
        a = CpanDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cpan-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CPAN_TOKEN"), reason="CPAN_TOKEN not set")


def test_cpan_description_health():
    async def _run():
        a = CpanDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
