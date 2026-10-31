import asyncio
from picard.adapters.tezos_annotation_note_adapter import TezosAnnotationNoteAdapter


def test_tezos_annotation_note_round_trip(tmp_path):
    async def _run():
        a = TezosAnnotationNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tezos-annotation-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_tezos_annotation_note_health(tmp_path):
    async def _run():
        a = TezosAnnotationNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
