import asyncio
from picard.adapters.nextrequest_note_adapter import NextrequestNoteAdapter

def test_nextrequest_note_round_trip(tmp_path):
    async def _run():
        a = NextrequestNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nextrequest-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_nextrequest_note_health(tmp_path):
    async def _run():
        a = NextrequestNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
