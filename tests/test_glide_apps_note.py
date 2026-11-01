import asyncio, os
import pytest
from picard.adapters.glide_apps_note_adapter import GlideAppsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GLIDE_APPS_TOKEN"),
    reason="GLIDE_APPS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GLIDE_APPS_TOKEN"), reason="GLIDE_APPS_TOKEN not set")


def test_glide_apps_note_round_trip():
    async def _run():
        a = GlideAppsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "glide-apps-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GLIDE_APPS_TOKEN"), reason="GLIDE_APPS_TOKEN not set")


def test_glide_apps_note_health():
    async def _run():
        a = GlideAppsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
