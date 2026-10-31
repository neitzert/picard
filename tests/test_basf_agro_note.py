import asyncio
from picard.adapters.basf_agro_note_adapter import BasfAgroNoteAdapter

def test_basf_agro_note_round_trip(tmp_path):
    async def _run():
        a = BasfAgroNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "basf-agro-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_basf_agro_note_health(tmp_path):
    async def _run():
        a = BasfAgroNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
