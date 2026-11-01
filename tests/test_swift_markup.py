import asyncio, os
import pytest
from picard.adapters.swift_markup_adapter import SwiftMarkupAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SWIFT_MARKUP_TOKEN"),
    reason="SWIFT_MARKUP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SWIFT_MARKUP_TOKEN"), reason="SWIFT_MARKUP_TOKEN not set")


def test_swift_markup_round_trip():
    async def _run():
        a = SwiftMarkupAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "swift-markup"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SWIFT_MARKUP_TOKEN"), reason="SWIFT_MARKUP_TOKEN not set")


def test_swift_markup_health():
    async def _run():
        a = SwiftMarkupAdapter()
        assert await a.health_check()
    asyncio.run(_run())
