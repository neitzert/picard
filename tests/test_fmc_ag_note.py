import asyncio
from picard.adapters.fmc_ag_note_adapter import FmcAgNoteAdapter

def test_fmc_ag_note_round_trip(tmp_path):
    async def _run():
        a = FmcAgNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fmc-ag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_fmc_ag_note_health(tmp_path):
    async def _run():
        a = FmcAgNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
