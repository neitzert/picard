import asyncio, os
import pytest
from picard.adapters.vmware_srm_note_adapter import VmwareSrmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VMWARE_SRM_TOKEN"),
    reason="VMWARE_SRM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VMWARE_SRM_TOKEN"), reason="VMWARE_SRM_TOKEN not set")


def test_vmware_srm_note_round_trip():
    async def _run():
        a = VmwareSrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vmware-srm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VMWARE_SRM_TOKEN"), reason="VMWARE_SRM_TOKEN not set")


def test_vmware_srm_note_health():
    async def _run():
        a = VmwareSrmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
