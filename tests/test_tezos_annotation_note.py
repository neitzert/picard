import asyncio, os
import pytest
from picard.adapters.tezos_annotation_note_adapter import TezosAnnotationNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TEZOS_ANNOTATION_TOKEN"),
    reason="TEZOS_ANNOTATION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TEZOS_ANNOTATION_TOKEN"), reason="TEZOS_ANNOTATION_TOKEN not set")


def test_tezos_annotation_note_round_trip():
    async def _run():
        a = TezosAnnotationNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tezos-annotation-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TEZOS_ANNOTATION_TOKEN"), reason="TEZOS_ANNOTATION_TOKEN not set")


def test_tezos_annotation_note_health():
    async def _run():
        a = TezosAnnotationNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
