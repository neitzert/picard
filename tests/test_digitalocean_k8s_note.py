import asyncio, os
import pytest
from picard.adapters.digitalocean_k8s_note_adapter import DigitaloceanK8sNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KUBECONFIG"),
    reason="KUBECONFIG not set",
)



@pytest.mark.skipif(not os.getenv("DIGITALOCEAN_K8S_TOKEN"), reason="DIGITALOCEAN_K8S_TOKEN not set")


def test_digitalocean_k8s_note_round_trip():
    async def _run():
        a = DigitaloceanK8sNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "digitalocean-k8s-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DIGITALOCEAN_K8S_TOKEN"), reason="DIGITALOCEAN_K8S_TOKEN not set")


def test_digitalocean_k8s_note_health():
    async def _run():
        a = DigitaloceanK8sNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
