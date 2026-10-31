import asyncio
from picard.adapters.square_appointments_note_adapter import SquareAppointmentsNoteAdapter


def test_square_appointments_note_round_trip(tmp_path):
    async def _run():
        a = SquareAppointmentsNoteAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "square-appointments-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


def test_square_appointments_note_health(tmp_path):
    async def _run():
        a = SquareAppointmentsNoteAdapter(storage_dir=tmp_path)
        assert await a.health_check()
    asyncio.run(_run())
