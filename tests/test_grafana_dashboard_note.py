import asyncio, os
import pytest
from picard.adapters.grafana_dashboard_note_adapter import GrafanaDashboardNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GRAFANA_DASHBOARD_TOKEN"),
    reason="GRAFANA_DASHBOARD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GRAFANA_DASHBOARD_TOKEN"), reason="GRAFANA_DASHBOARD_TOKEN not set")

def test_grafana_dashboard_note_round_trip():
    async def _run():
        a = GrafanaDashboardNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "grafana-dashboard-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GRAFANA_DASHBOARD_TOKEN"), reason="GRAFANA_DASHBOARD_TOKEN not set")

def test_grafana_dashboard_note_health():
    async def _run():
        a = GrafanaDashboardNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
