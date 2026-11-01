import asyncio, os
import pytest
from picard.adapters.openapi_example_note_adapter import OpenapiExampleNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OPENAPI_EXAMPLE_TOKEN"),
    reason="OPENAPI_EXAMPLE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OPENAPI_EXAMPLE_TOKEN"), reason="OPENAPI_EXAMPLE_TOKEN not set")


def test_openapi_example_note_round_trip():
    async def _run():
        a = OpenapiExampleNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "openapi-example-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OPENAPI_EXAMPLE_TOKEN"), reason="OPENAPI_EXAMPLE_TOKEN not set")


def test_openapi_example_note_health():
    async def _run():
        a = OpenapiExampleNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
