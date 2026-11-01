import asyncio, os
import pytest
from picard.adapters.preprints_org_note_adapter import PreprintsOrgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PREPRINTS_ORG_TOKEN"),
    reason="PREPRINTS_ORG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PREPRINTS_ORG_TOKEN"), reason="PREPRINTS_ORG_TOKEN not set")


def test_preprints_org_note_round_trip():
    async def _run():
        a = PreprintsOrgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "preprints-org-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PREPRINTS_ORG_TOKEN"), reason="PREPRINTS_ORG_TOKEN not set")


def test_preprints_org_note_health():
    async def _run():
        a = PreprintsOrgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
