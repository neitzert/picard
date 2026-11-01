import asyncio, os
import pytest
from picard.adapters.haskell_haddock_adapter import HaskellHaddockAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HASKELL_HADDOCK_TOKEN"),
    reason="HASKELL_HADDOCK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HASKELL_HADDOCK_TOKEN"), reason="HASKELL_HADDOCK_TOKEN not set")


def test_haskell_haddock_round_trip():
    async def _run():
        a = HaskellHaddockAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "haskell-haddock"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HASKELL_HADDOCK_TOKEN"), reason="HASKELL_HADDOCK_TOKEN not set")


def test_haskell_haddock_health():
    async def _run():
        a = HaskellHaddockAdapter()
        assert await a.health_check()
    asyncio.run(_run())
