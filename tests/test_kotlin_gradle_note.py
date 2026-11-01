import asyncio, os
import pytest
from picard.adapters.kotlin_gradle_note_adapter import KotlinGradleNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KOTLIN_GRADLE_TOKEN"),
    reason="KOTLIN_GRADLE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("KOTLIN_GRADLE_TOKEN"), reason="KOTLIN_GRADLE_TOKEN not set")

def test_kotlin_gradle_note_round_trip():
    async def _run():
        a = KotlinGradleNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kotlin-gradle-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("KOTLIN_GRADLE_TOKEN"), reason="KOTLIN_GRADLE_TOKEN not set")

def test_kotlin_gradle_note_health():
    async def _run():
        a = KotlinGradleNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
