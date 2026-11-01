import asyncio, os
import pytest
from picard.adapters.oss_vet_note_adapter import OssVetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OSS_VET_TOKEN"),
    reason="OSS_VET_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OSS_VET_TOKEN"), reason="OSS_VET_TOKEN not set")


def test_oss_vet_note_round_trip():
    async def _run():
        a = OssVetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "oss-vet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OSS_VET_TOKEN"), reason="OSS_VET_TOKEN not set")


def test_oss_vet_note_health():
    async def _run():
        a = OssVetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
