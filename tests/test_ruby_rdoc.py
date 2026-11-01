import asyncio, os
import pytest
from picard.adapters.ruby_rdoc_adapter import RubyRdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RUBY_RDOC_TOKEN"),
    reason="RUBY_RDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("RUBY_RDOC_TOKEN"), reason="RUBY_RDOC_TOKEN not set")


def test_ruby_rdoc_round_trip():
    async def _run():
        a = RubyRdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ruby-rdoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("RUBY_RDOC_TOKEN"), reason="RUBY_RDOC_TOKEN not set")


def test_ruby_rdoc_health():
    async def _run():
        a = RubyRdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
