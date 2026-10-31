import asyncio
from picard.adapters.ieee1722_note_adapter import Ieee1722NoteAdapter


def test_ieee1722_note_round_trip(tmp_path):
    async def _run():
        a = Ieee1722NoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ieee1722-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_ieee1722_note_health(tmp_path):
    async def _run():
        a = Ieee1722NoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
