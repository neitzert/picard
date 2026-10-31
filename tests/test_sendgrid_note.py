import asyncio
from picard.adapters.sendgrid_note_adapter import SendgridNoteAdapter

def test_sendgrid_note_round_trip(tmp_path):
    async def _run():
        a = SendgridNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sendgrid-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

def test_sendgrid_note_health(tmp_path):
    async def _run():
        a = SendgridNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
