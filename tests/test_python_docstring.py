import asyncio, os
import pytest
from picard.adapters.python_docstring_adapter import PythonDocstringAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PYTHON_DOCSTRING_TOKEN"),
    reason="PYTHON_DOCSTRING_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PYTHON_DOCSTRING_TOKEN"), reason="PYTHON_DOCSTRING_TOKEN not set")


def test_python_docstring_round_trip():
    async def _run():
        a = PythonDocstringAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "python-docstring"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PYTHON_DOCSTRING_TOKEN"), reason="PYTHON_DOCSTRING_TOKEN not set")


def test_python_docstring_health():
    async def _run():
        a = PythonDocstringAdapter()
        assert await a.health_check()
    asyncio.run(_run())
