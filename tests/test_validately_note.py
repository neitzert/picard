import asyncio
from picard.adapters.validately_note_adapter import ValidatelyNoteAdapter

def test_validately_note_round_trip(tmp_path):
    async def _run():
        a = ValidatelyNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "validately-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_validately_note_health(tmp_path):
    async def _run():
        a = ValidatelyNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
