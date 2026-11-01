import asyncio, os
import pytest
from picard.adapters.clojure_docstring_adapter import ClojureDocstringAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CLOJURE_DOCSTRING_TOKEN"),
    reason="CLOJURE_DOCSTRING_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CLOJURE_DOCSTRING_TOKEN"), reason="CLOJURE_DOCSTRING_TOKEN not set")


def test_clojure_docstring_round_trip():
    async def _run():
        a = ClojureDocstringAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "clojure-docstring"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CLOJURE_DOCSTRING_TOKEN"), reason="CLOJURE_DOCSTRING_TOKEN not set")


def test_clojure_docstring_health():
    async def _run():
        a = ClojureDocstringAdapter()
        assert await a.health_check()
    asyncio.run(_run())
