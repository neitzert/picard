import asyncio
from picard.adapters.userback_note_adapter import UserbackNoteAdapter

def test_userback_note_round_trip(tmp_path):
    async def _run():
        a = UserbackNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "userback-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_userback_note_health(tmp_path):
    async def _run():
        a = UserbackNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
