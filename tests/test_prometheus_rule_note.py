import asyncio, os
import pytest
from picard.adapters.prometheus_rule_note_adapter import PrometheusRuleNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PROMETHEUS_RULE_TOKEN"),
    reason="PROMETHEUS_RULE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PROMETHEUS_RULE_TOKEN"), reason="PROMETHEUS_RULE_TOKEN not set")

def test_prometheus_rule_note_round_trip():
    async def _run():
        a = PrometheusRuleNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "prometheus-rule-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PROMETHEUS_RULE_TOKEN"), reason="PROMETHEUS_RULE_TOKEN not set")

def test_prometheus_rule_note_health():
    async def _run():
        a = PrometheusRuleNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
