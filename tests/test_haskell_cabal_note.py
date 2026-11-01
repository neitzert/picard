import asyncio, os
import pytest
from picard.adapters.haskell_cabal_note_adapter import HaskellCabalNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HASKELL_CABAL_TOKEN"),
    reason="HASKELL_CABAL_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HASKELL_CABAL_TOKEN"), reason="HASKELL_CABAL_TOKEN not set")

def test_haskell_cabal_note_round_trip():
    async def _run():
        a = HaskellCabalNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "haskell-cabal-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HASKELL_CABAL_TOKEN"), reason="HASKELL_CABAL_TOKEN not set")

def test_haskell_cabal_note_health():
    async def _run():
        a = HaskellCabalNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
