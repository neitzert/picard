import asyncio, os
import pytest
from picard.adapters.swift_package_note_adapter import SwiftPackageNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SWIFT_PACKAGE_TOKEN"),
    reason="SWIFT_PACKAGE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SWIFT_PACKAGE_TOKEN"), reason="SWIFT_PACKAGE_TOKEN not set")

def test_swift_package_note_round_trip():
    async def _run():
        a = SwiftPackageNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "swift-package-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SWIFT_PACKAGE_TOKEN"), reason="SWIFT_PACKAGE_TOKEN not set")

def test_swift_package_note_health():
    async def _run():
        a = SwiftPackageNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
