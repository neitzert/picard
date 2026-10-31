import asyncio
from picard.adapters.dude_solutions_note_adapter import DudeSolutionsNoteAdapter

def test_dude_solutions_note_round_trip(tmp_path):
    async def _run():
        a = DudeSolutionsNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dude-solutions-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_dude_solutions_note_health(tmp_path):
    async def _run():
        a = DudeSolutionsNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
