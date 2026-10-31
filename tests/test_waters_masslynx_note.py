import asyncio
from picard.adapters.waters_masslynx_note_adapter import WatersMasslynxNoteAdapter


def test_waters_masslynx_note_round_trip(tmp_path):
    async def _run():
        a = WatersMasslynxNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "waters-masslynx-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_waters_masslynx_note_health(tmp_path):
    async def _run():
        a = WatersMasslynxNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
