import asyncio, os
import pytest
from picard.adapters.elixir_exdoc_adapter import ElixirExdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ELIXIR_EXDOC_TOKEN"),
    reason="ELIXIR_EXDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ELIXIR_EXDOC_TOKEN"), reason="ELIXIR_EXDOC_TOKEN not set")


def test_elixir_exdoc_round_trip():
    async def _run():
        a = ElixirExdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "elixir-exdoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ELIXIR_EXDOC_TOKEN"), reason="ELIXIR_EXDOC_TOKEN not set")


def test_elixir_exdoc_health():
    async def _run():
        a = ElixirExdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
