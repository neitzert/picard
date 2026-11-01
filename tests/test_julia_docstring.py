import asyncio, os
import pytest
from picard.adapters.julia_docstring_adapter import JuliaDocstringAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JULIA_DOCSTRING_TOKEN"),
    reason="JULIA_DOCSTRING_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("JULIA_DOCSTRING_TOKEN"), reason="JULIA_DOCSTRING_TOKEN not set")


def test_julia_docstring_round_trip():
    async def _run():
        a = JuliaDocstringAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "julia-docstring"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("JULIA_DOCSTRING_TOKEN"), reason="JULIA_DOCSTRING_TOKEN not set")


def test_julia_docstring_health():
    async def _run():
        a = JuliaDocstringAdapter()
        assert await a.health_check()
    asyncio.run(_run())
