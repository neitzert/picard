import asyncio, os
import pytest
from picard.adapters.victoria_metrics_note_adapter import VictoriaMetricsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)



@pytest.mark.skipif(not os.getenv("VICTORIA_METRICS_TOKEN"), reason="VICTORIA_METRICS_TOKEN not set")


def test_victoria_metrics_note_round_trip():
    async def _run():
        a = VictoriaMetricsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "victoria-metrics-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VICTORIA_METRICS_TOKEN"), reason="VICTORIA_METRICS_TOKEN not set")


def test_victoria_metrics_note_health():
    async def _run():
        a = VictoriaMetricsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
