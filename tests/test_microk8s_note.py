import asyncio, os
import pytest
from picard.adapters.microk8s_note_adapter import Microk8sNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KUBECONFIG"),
    reason="KUBECONFIG not set",
)



@pytest.mark.skipif(not os.getenv("MICROK8S_TOKEN"), reason="MICROK8S_TOKEN not set")


def test_microk8s_note_round_trip():
    async def _run():
        a = Microk8sNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "microk8s-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MICROK8S_TOKEN"), reason="MICROK8S_TOKEN not set")


def test_microk8s_note_health():
    async def _run():
        a = Microk8sNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
