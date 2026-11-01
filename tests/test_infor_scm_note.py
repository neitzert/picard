import asyncio, os
import pytest
from picard.adapters.infor_scm_note_adapter import InforScmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INFOR_SCM_TOKEN"),
    reason="INFOR_SCM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("INFOR_SCM_TOKEN"), reason="INFOR_SCM_TOKEN not set")


def test_infor_scm_note_round_trip():
    async def _run():
        a = InforScmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "infor-scm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("INFOR_SCM_TOKEN"), reason="INFOR_SCM_TOKEN not set")


def test_infor_scm_note_health():
    async def _run():
        a = InforScmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
