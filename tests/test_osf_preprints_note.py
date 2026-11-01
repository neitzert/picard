import asyncio, os
import pytest
from picard.adapters.osf_preprints_note_adapter import OsfPreprintsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OSF_PREPRINTS_TOKEN"),
    reason="OSF_PREPRINTS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OSF_PREPRINTS_TOKEN"), reason="OSF_PREPRINTS_TOKEN not set")


def test_osf_preprints_note_round_trip():
    async def _run():
        a = OsfPreprintsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "osf-preprints-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OSF_PREPRINTS_TOKEN"), reason="OSF_PREPRINTS_TOKEN not set")


def test_osf_preprints_note_health():
    async def _run():
        a = OsfPreprintsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
