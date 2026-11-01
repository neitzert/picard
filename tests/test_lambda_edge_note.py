import asyncio, os
import pytest
from picard.adapters.lambda_edge_note_adapter import LambdaEdgeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LAMBDA_EDGE_TOKEN"),
    reason="LAMBDA_EDGE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LAMBDA_EDGE_TOKEN"), reason="LAMBDA_EDGE_TOKEN not set")


def test_lambda_edge_note_round_trip():
    async def _run():
        a = LambdaEdgeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lambda-edge-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LAMBDA_EDGE_TOKEN"), reason="LAMBDA_EDGE_TOKEN not set")


def test_lambda_edge_note_health():
    async def _run():
        a = LambdaEdgeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
