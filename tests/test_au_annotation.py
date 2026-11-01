import asyncio, os
import pytest
from picard.adapters.au_annotation_adapter import AuAnnotationAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AU_ANNOTATION_TOKEN"),
    reason="AU_ANNOTATION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AU_ANNOTATION_TOKEN"), reason="AU_ANNOTATION_TOKEN not set")


def test_au_annotation_round_trip():
    async def _run():
        a = AuAnnotationAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "au-annotation"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AU_ANNOTATION_TOKEN"), reason="AU_ANNOTATION_TOKEN not set")


def test_au_annotation_health():
    async def _run():
        a = AuAnnotationAdapter()
        assert await a.health_check()
    asyncio.run(_run())
