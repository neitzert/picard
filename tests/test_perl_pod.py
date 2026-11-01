import asyncio, os
import pytest
from picard.adapters.perl_pod_adapter import PerlPodAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PERL_POD_TOKEN"),
    reason="PERL_POD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PERL_POD_TOKEN"), reason="PERL_POD_TOKEN not set")


def test_perl_pod_round_trip():
    async def _run():
        a = PerlPodAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "perl-pod"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PERL_POD_TOKEN"), reason="PERL_POD_TOKEN not set")


def test_perl_pod_health():
    async def _run():
        a = PerlPodAdapter()
        assert await a.health_check()
    asyncio.run(_run())
