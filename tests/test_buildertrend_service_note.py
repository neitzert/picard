import asyncio, os
import pytest
from picard.adapters.buildertrend_service_note_adapter import BuildertrendServiceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BUILDERTREND_SERVICE_TOKEN"),
    reason="BUILDERTREND_SERVICE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BUILDERTREND_SERVICE_TOKEN"), reason="BUILDERTREND_SERVICE_TOKEN not set")


def test_buildertrend_service_note_round_trip():
    async def _run():
        a = BuildertrendServiceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "buildertrend-service-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BUILDERTREND_SERVICE_TOKEN"), reason="BUILDERTREND_SERVICE_TOKEN not set")


def test_buildertrend_service_note_health():
    async def _run():
        a = BuildertrendServiceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
