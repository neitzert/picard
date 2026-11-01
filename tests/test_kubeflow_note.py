import asyncio, os
import pytest
from picard.adapters.kubeflow_note_adapter import KubeflowNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KUBECONFIG"),
    reason="KUBECONFIG not set",
)


@pytest.mark.skipif(not os.getenv("KUBEFLOW_TOKEN"), reason="KUBEFLOW_TOKEN not set")

def test_kubeflow_note_round_trip():
    async def _run():
        a = KubeflowNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kubeflow-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("KUBEFLOW_TOKEN"), reason="KUBEFLOW_TOKEN not set")

def test_kubeflow_note_health():
    async def _run():
        a = KubeflowNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
