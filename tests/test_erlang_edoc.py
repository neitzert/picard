import asyncio, os
import pytest
from picard.adapters.erlang_edoc_adapter import ErlangEdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ERLANG_EDOC_TOKEN"),
    reason="ERLANG_EDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ERLANG_EDOC_TOKEN"), reason="ERLANG_EDOC_TOKEN not set")


def test_erlang_edoc_round_trip():
    async def _run():
        a = ErlangEdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "erlang-edoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ERLANG_EDOC_TOKEN"), reason="ERLANG_EDOC_TOKEN not set")


def test_erlang_edoc_health():
    async def _run():
        a = ErlangEdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
