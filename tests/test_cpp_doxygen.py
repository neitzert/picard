import asyncio, os
import pytest
from picard.adapters.cpp_doxygen_adapter import CppDoxygenAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CPP_DOXYGEN_TOKEN"),
    reason="CPP_DOXYGEN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CPP_DOXYGEN_TOKEN"), reason="CPP_DOXYGEN_TOKEN not set")


def test_cpp_doxygen_round_trip():
    async def _run():
        a = CppDoxygenAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cpp-doxygen"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CPP_DOXYGEN_TOKEN"), reason="CPP_DOXYGEN_TOKEN not set")


def test_cpp_doxygen_health():
    async def _run():
        a = CppDoxygenAdapter()
        assert await a.health_check()
    asyncio.run(_run())
